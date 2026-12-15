"""Coverage (Slice 2, D-035), compliance (Slice 3, D-046), and verdict, substitution, rule
approval and audit (Slice 4, D-058) endpoints, and delivery risks and the what-if (Slice 10, D-105).
All data is synthetic."""

import datetime

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework import status as http
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from shop import compliance, coverage, deviations, verdict, whatif, workflow
from shop.models import AuditEvent, SubstitutionRequest


class AsOfSerializer(serializers.Serializer):
    as_of = serializers.DateField(
        required=False,
        error_messages={"invalid": "Give the date as YYYY-MM-DD, for example 2027-01-04."},
    )


class SourceSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(
        choices=[
            coverage.SourceKind.STOCK,
            coverage.SourceKind.PURCHASE_ORDER,
            coverage.SourceKind.PENDING_RECEIPT,
        ]
    )
    reference = serializers.CharField(allow_null=True, help_text="PO line or receipt number.")
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    date = serializers.DateField(
        allow_null=True, help_text="When it is available, or null if unknown."
    )


class LineSerializer(serializers.Serializer):
    line_number = serializers.IntegerField()
    part = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    status = serializers.ChoiceField(
        choices=[
            coverage.LineStatus.COVERED,
            coverage.LineStatus.NEEDS_REVIEW,
            coverage.LineStatus.SHORT,
        ]
    )
    covered_date = serializers.DateField(allow_null=True)
    short_quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    sources = SourceSerializer(many=True)
    reasons = serializers.ListField(child=serializers.CharField())


class JobCoverageSerializer(serializers.Serializer):
    job_number = serializers.CharField()
    priority = serializers.IntegerField()
    promised_ship_date = serializers.DateField()
    status = serializers.ChoiceField(
        choices=[
            coverage.Status.ON_TIME,
            coverage.Status.AT_RISK,
            coverage.Status.NEEDS_REVIEW,
            coverage.Status.SHORT,
        ]
    )
    start_date = serializers.DateField(allow_null=True)
    production_days = serializers.IntegerField(allow_null=True)
    ship_date = serializers.DateField(allow_null=True)
    reasons = serializers.ListField(child=serializers.CharField())
    lines = LineSerializer(many=True)


class ShortJobSerializer(serializers.Serializer):
    job_number = serializers.CharField()
    short_quantity = serializers.DecimalField(max_digits=12, decimal_places=3)


class ShortageSerializer(serializers.Serializer):
    part = serializers.CharField()
    total_short = serializers.DecimalField(max_digits=12, decimal_places=3)
    lead_time_days = serializers.IntegerField()
    most_urgent_priority = serializers.IntegerField()
    jobs = ShortJobSerializer(many=True)


class JobCoverageResponse(serializers.Serializer):
    as_of = serializers.DateField()
    job = JobCoverageSerializer()


class AllCoverageResponse(serializers.Serializer):
    as_of = serializers.DateField()
    jobs = JobCoverageSerializer(many=True)


class ShortagesResponse(serializers.Serializer):
    as_of = serializers.DateField()
    shortages = ShortageSerializer(many=True)


AS_OF_PARAMETER = OpenApiParameter(
    "as_of",
    datetime.date,
    description="Evaluation date, YYYY-MM-DD. Defaults to today.",
)


def _as_of(request):
    query = AsOfSerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    return query.validated_data.get("as_of") or datetime.date.today()


class JobCoverageView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=JobCoverageResponse)
    def get(self, request, job_number):
        as_of = _as_of(request)
        try:
            result = coverage.job_coverage(job_number, as_of)
        except coverage.UnknownJob:
            raise NotFound(f"No job {job_number}.") from None
        return Response(JobCoverageResponse({"as_of": as_of, "job": result}).data)


class AllCoverageView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=AllCoverageResponse)
    def get(self, request):
        as_of = _as_of(request)
        jobs = coverage.evaluate(as_of)
        return Response(AllCoverageResponse({"as_of": as_of, "jobs": jobs}).data)


class ShortagesView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=ShortagesResponse)
    def get(self, request):
        as_of = _as_of(request)
        result = coverage.shortages(as_of)
        return Response(ShortagesResponse({"as_of": as_of, "shortages": result}).data)


RESULT_CHOICES = [
    compliance.Result.PASS,
    compliance.Result.FAIL,
    compliance.Result.NEEDS_REVIEW,
    compliance.Result.NOT_APPLICABLE,
]


class RuleSerializer(serializers.Serializer):
    id = serializers.CharField()
    title = serializers.CharField()
    statement = serializers.CharField()
    source = serializers.CharField()
    proposed_by = serializers.CharField(help_text="Who proposed the rule, to ask about it.")
    reviewer = serializers.CharField(allow_null=True)
    reviewed_on = serializers.DateField(allow_null=True)
    status = serializers.CharField(help_text="Only 'reviewed' lets the rule pass a job.")


class RuleResultSerializer(serializers.Serializer):
    rule_id = serializers.CharField()
    title = serializers.CharField()
    reviewed = serializers.BooleanField()
    status = serializers.ChoiceField(choices=RESULT_CHOICES)
    reasons = serializers.ListField(child=serializers.CharField())


class PartProblemSerializer(serializers.Serializer):
    line_number = serializers.IntegerField()
    part = serializers.CharField()
    kind = serializers.ChoiceField(
        choices=[
            compliance.ProblemKind.RATING_TOO_LOW,
            compliance.ProblemKind.RATING_MISSING,
            compliance.ProblemKind.ENGINEER_CHECK,
            compliance.ProblemKind.NOT_LISTED,
            compliance.ProblemKind.SUBSTITUTE_REFUSED,
            compliance.ProblemKind.RATING_DEFAULTED,
        ]
    )
    rating_a = serializers.IntegerField(
        allow_null=True, help_text="The rating the part counts at, or null if unknown."
    )


class JobComplianceSerializer(serializers.Serializer):
    job_number = serializers.CharField()
    status = serializers.ChoiceField(choices=RESULT_CHOICES[:3])
    required_sccr_a = serializers.IntegerField()
    computed_sccr_a = serializers.IntegerField(
        allow_null=True, help_text="The weakest-link rating, or null if a rating is unknown."
    )
    results = RuleResultSerializer(many=True)
    part_problems = PartProblemSerializer(
        many=True, help_text="Power-circuit parts behind the results, in line order."
    )


class JobComplianceResponse(serializers.Serializer):
    as_of = serializers.DateField()
    job = JobComplianceSerializer()


class AllComplianceResponse(serializers.Serializer):
    as_of = serializers.DateField()
    jobs = JobComplianceSerializer(many=True)


class RulesResponse(serializers.Serializer):
    rules = RuleSerializer(many=True)


class JobComplianceView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=JobComplianceResponse)
    def get(self, request, job_number):
        as_of = _as_of(request)
        try:
            result = compliance.job_compliance(job_number, as_of)
        except compliance.UnknownJob:
            raise NotFound(f"No job {job_number}.") from None
        return Response(JobComplianceResponse({"as_of": as_of, "job": result}).data)


class AllComplianceView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=AllComplianceResponse)
    def get(self, request):
        as_of = _as_of(request)
        jobs = compliance.evaluate(as_of)
        return Response(AllComplianceResponse({"as_of": as_of, "jobs": jobs}).data)


class RulesView(APIView):
    @extend_schema(responses=RulesResponse)
    def get(self, request):
        return Response(RulesResponse({"rules": compliance.load_rules()}).data)


class DeviationSerializer(serializers.Serializer):
    substitution_id = serializers.IntegerField()
    line_number = serializers.IntegerField()
    original_part = serializers.CharField()
    substitute = serializers.CharField()
    approved_by = serializers.CharField(allow_null=True, help_text="Null if not yet approved.")
    reason = serializers.CharField()


VERDICT_CHOICES = [
    verdict.Verdict.BLOCKED,
    verdict.Verdict.NEEDS_REVIEW,
    verdict.Verdict.AT_RISK,
    verdict.Verdict.READY_WITH_DEVIATIONS,
    verdict.Verdict.READY,
]


class JobVerdictSerializer(serializers.Serializer):
    job_number = serializers.CharField()
    verdict = serializers.ChoiceField(choices=VERDICT_CHOICES)
    supply_status = serializers.CharField()
    compliance_status = serializers.CharField()
    promised_ship_date = serializers.DateField()
    ship_date = serializers.DateField(allow_null=True)
    required_sccr_a = serializers.IntegerField()
    computed_sccr_a = serializers.IntegerField(allow_null=True)
    deviations = DeviationSerializer(many=True)
    reasons = serializers.ListField(child=serializers.CharField())


class JobVerdictResponse(serializers.Serializer):
    as_of = serializers.DateField()
    job = JobVerdictSerializer()


class AllVerdictsResponse(serializers.Serializer):
    as_of = serializers.DateField()
    jobs = JobVerdictSerializer(many=True)


class SubstitutionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    job_number = serializers.CharField(source="bom_line.job.job_number")
    line_number = serializers.IntegerField(source="bom_line.line_number")
    original_part = serializers.CharField(source="bom_line.part.part_number")
    substitute = serializers.CharField(source="substitute.part_number")
    reason = serializers.CharField()
    status = serializers.ChoiceField(choices=SubstitutionRequest.Status.choices)
    requested_by = serializers.CharField(source="requested_by.username")
    requested_at = serializers.DateTimeField()
    decided_by = serializers.CharField(source="decided_by.username", allow_null=True)
    decided_at = serializers.DateTimeField(allow_null=True)
    decision_reason = serializers.CharField(allow_blank=True)


class SubstitutionDetailSerializer(SubstitutionSerializer):
    before = JobVerdictSerializer(help_text="The job's verdict without this substitution.")
    after = JobVerdictSerializer(help_text="The job's verdict with it treated as approved.")
    approval_refused_because = serializers.ListField(
        child=serializers.CharField(),
        help_text="Why approval would be refused now; empty if it would not be.",
    )


class SubstitutionListResponse(serializers.Serializer):
    substitutions = SubstitutionSerializer(many=True)


class SubstitutionCreateSerializer(serializers.Serializer):
    job_number = serializers.CharField()
    line_number = serializers.IntegerField(min_value=1)
    substitute = serializers.CharField(help_text="Part number of the substitute.")
    reason = serializers.CharField(allow_blank=True)


class DecisionSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=True)


class RefusedSerializer(serializers.Serializer):
    detail = serializers.CharField()
    reasons = serializers.ListField(child=serializers.CharField())


class AuditEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEvent
        fields = ["at", "actor", "action", "target", "details"]


class AuditResponse(serializers.Serializer):
    events = AuditEventSerializer(many=True)


def _workflow(call):
    """Run a workflow change and turn its errors into plain API responses."""
    try:
        return call()
    except workflow.NotAllowed as exc:
        raise PermissionDenied(str(exc)) from None
    except workflow.Missing as exc:
        raise NotFound(str(exc)) from None
    except workflow.Invalid as exc:
        raise ValidationError(exc.errors) from None


def _conflict(exc):
    return Response({"detail": str(exc), "reasons": exc.reasons}, status=http.HTTP_409_CONFLICT)


def _detail(request_record, as_of):
    job_number = request_record.bom_line.job.job_number
    data = SubstitutionSerializer(request_record).data
    data["before"] = JobVerdictSerializer(verdict.job_verdict(
        job_number, as_of, deviations.without_request(request_record)
    )).data
    data["after"] = JobVerdictSerializer(verdict.job_verdict(
        job_number, as_of, deviations.with_request(request_record)
    )).data
    data["approval_refused_because"] = workflow.refusal_reasons(request_record, as_of)
    return data


class JobVerdictView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=JobVerdictResponse)
    def get(self, request, job_number):
        as_of = _as_of(request)
        try:
            result = verdict.job_verdict(job_number, as_of)
        except verdict.UnknownJob:
            raise NotFound(f"No job {job_number}.") from None
        return Response(JobVerdictResponse({"as_of": as_of, "job": result}).data)


class AllVerdictsView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=AllVerdictsResponse)
    def get(self, request):
        as_of = _as_of(request)
        jobs = verdict.evaluate(as_of)
        return Response(AllVerdictsResponse({"as_of": as_of, "jobs": jobs}).data)


class SubstitutionsView(APIView):
    @extend_schema(operation_id="substitutions_list", responses=SubstitutionListResponse)
    def get(self, request):
        records = SubstitutionRequest.objects.select_related(
            "bom_line__job", "bom_line__part", "substitute", "requested_by", "decided_by"
        ).order_by("pk")
        return Response(SubstitutionListResponse({"substitutions": records}).data)

    @extend_schema(
        parameters=[AS_OF_PARAMETER],
        request=SubstitutionCreateSerializer,
        responses={201: SubstitutionDetailSerializer},
    )
    def post(self, request):
        as_of = _as_of(request)
        body = SubstitutionCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        record = _workflow(
            lambda: workflow.request_substitution(request.user, **body.validated_data)
        )
        return Response(_detail(record, as_of), status=http.HTTP_201_CREATED)


class SubstitutionView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=SubstitutionDetailSerializer)
    def get(self, request, request_id):
        as_of = _as_of(request)
        record = _workflow(lambda: workflow.get_request(request_id))
        return Response(_detail(record, as_of))


class _DecisionView(APIView):
    approve = None

    def post(self, request, request_id):
        as_of = _as_of(request)
        body = DecisionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            record = _workflow(lambda: workflow.decide(
                request.user, request_id, self.approve, body.validated_data["reason"], as_of
            ))
        except workflow.Conflict as exc:
            return _conflict(exc)
        return Response(_detail(record, as_of))


DECISION_SCHEMA = extend_schema(
    parameters=[AS_OF_PARAMETER],
    request=DecisionSerializer,
    responses={200: SubstitutionDetailSerializer, 409: RefusedSerializer},
)


class ApproveSubstitutionView(_DecisionView):
    approve = True

    @DECISION_SCHEMA
    def post(self, request, request_id):
        return super().post(request, request_id)


class RejectSubstitutionView(_DecisionView):
    approve = False

    @DECISION_SCHEMA
    def post(self, request, request_id):
        return super().post(request, request_id)


class ApproveRuleView(APIView):
    @extend_schema(request=None, responses={201: RuleSerializer, 409: RefusedSerializer})
    def post(self, request, rule_id):
        try:
            rule = _workflow(lambda: workflow.approve_rule(request.user, rule_id))
        except workflow.Conflict as exc:
            return _conflict(exc)
        return Response(RuleSerializer(rule).data, status=http.HTTP_201_CREATED)


class RiskSerializer(serializers.Serializer):
    reference = serializers.CharField(help_text="The purchase-order line, as 'PO-41 line 1'.")
    promised_date = serializers.DateField(help_text="When the supplier promised it.")
    first_late_date = serializers.DateField(
        help_text="If it arrives on this day or later, the job misses its promised ship date."
    )
    job_number = serializers.CharField()
    promised_ship_date = serializers.DateField()


class RisksResponse(serializers.Serializer):
    as_of = serializers.DateField()
    risks = RiskSerializer(many=True)


class DeliveryRisksView(APIView):
    @extend_schema(
        description="How late each delivery can be before a job misses its promised ship date, "
        "fewest days to spare first. Each delivery is moved alone.",
        parameters=[AS_OF_PARAMETER],
        responses=RisksResponse,
    )
    def get(self, request):
        as_of = _as_of(request)
        return Response(RisksResponse({"as_of": as_of, "risks": whatif.risks(as_of)}).data)


class DeliveryMoveSerializer(serializers.Serializer):
    reference = serializers.CharField(help_text="The purchase-order line, as 'PO-41 line 1'.")
    date = serializers.DateField(
        help_text="The day it arrives instead.",
        error_messages={"invalid": "Give the date as YYYY-MM-DD, for example 2027-01-04."},
    )


class WhatIfRequest(serializers.Serializer):
    deliveries = DeliveryMoveSerializer(many=True)


class JobChangeSerializer(serializers.Serializer):
    job_number = serializers.CharField()
    promised_ship_date = serializers.DateField()
    before_ship_date = serializers.DateField(allow_null=True)
    after_ship_date = serializers.DateField(allow_null=True)
    before_verdict = serializers.ChoiceField(choices=VERDICT_CHOICES)
    after_verdict = serializers.ChoiceField(choices=VERDICT_CHOICES)


class WhatIfResponse(serializers.Serializer):
    as_of = serializers.DateField()
    jobs = JobCoverageSerializer(many=True, help_text="Every job's coverage with the moves.")
    changes = JobChangeSerializer(
        many=True, help_text="Jobs whose ship date or verdict differs, in allocation order."
    )


class WhatIfView(APIView):
    @extend_schema(
        description="Work out which jobs change if deliveries arrive on other days. "
        "Nothing is saved.",
        parameters=[AS_OF_PARAMETER],
        request=WhatIfRequest,
        responses=WhatIfResponse,
    )
    def post(self, request):
        as_of = _as_of(request)
        body = WhatIfRequest(data=request.data)
        body.is_valid(raise_exception=True)
        moves = [(m["reference"], m["date"]) for m in body.validated_data["deliveries"]]
        try:
            jobs, changes = whatif.compare(moves, as_of)
        except whatif.Invalid as exc:
            raise ValidationError({"deliveries": [str(exc)]}) from None
        return Response(WhatIfResponse({"as_of": as_of, "jobs": jobs, "changes": changes}).data)


class AuditView(APIView):
    @extend_schema(responses=AuditResponse)
    def get(self, request):
        return Response(AuditResponse({"events": AuditEvent.objects.all()}).data)
