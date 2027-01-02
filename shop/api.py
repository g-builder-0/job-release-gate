"""Coverage (Slice 2, D-035), compliance (Slice 3, D-046), and verdict, substitution, rule
approval and audit (Slice 4, D-058) endpoints, delivery risks and the what-if (Slice 10, D-105),
and live delivery updates (Slice 11, D-110). All data is synthetic."""

import datetime

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework import status as http
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from shop import (
    compliance,
    coverage,
    delivery_updates,
    deviations,
    verdict,
    whatif,
    work_centers,
    workflow,
)
from shop.models import AuditEvent, DeliveryUpdate, ErpImport, Job, SubstitutionRequest


class AsOfSerializer(serializers.Serializer):
    as_of = serializers.DateField(
        required=False,
        error_messages={"invalid": "Give the date as YYYY-MM-DD, for example 2027-01-04."},
    )


def _not_open(exc):
    """A job that is not open: 404 with the plain reason and the job's status, so the screen can
    show a notice instead of an error (D-142)."""
    return Response({"detail": str(exc), "job_status": exc.status}, status=http.HTTP_404_NOT_FOUND)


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
        allow_null=True,
        help_text="When it is available, or null if unknown. A purchase-order line with no date "
        "confirmed by the supplier has null here (D-129).",
    )
    requested_date = serializers.DateField(
        allow_null=True,
        help_text="For a purchase-order line, the date the buyer asked for; otherwise null.",
    )


class LineSerializer(serializers.Serializer):
    line_number = serializers.IntegerField()
    part = serializers.CharField()
    quantity_required = serializers.DecimalField(max_digits=12, decimal_places=3)
    status = serializers.ChoiceField(
        choices=[
            coverage.LineStatus.COVERED,
            coverage.LineStatus.NEEDS_REVIEW,
            coverage.LineStatus.SHORT,
        ]
    )
    covered_date = serializers.DateField(
        allow_null=True,
        help_text="The first day the job can use all of this part. A delivery counts from the "
        "working day after it arrives, which allows for verifying it (D-221).",
    )
    short_quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    sources = SourceSerializer(many=True)
    reasons = serializers.ListField(child=serializers.CharField())


class StepDatesSerializer(serializers.Serializer):
    sequence = serializers.IntegerField()
    work_center = serializers.CharField()
    hours = serializers.DecimalField(max_digits=12, decimal_places=2)
    first_day = serializers.DateField()
    last_day = serializers.DateField()
    waits = serializers.BooleanField(
        help_text="Starts later because other jobs are using the work center (D-169)."
    )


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
    parts_date = serializers.DateField(
        allow_null=True,
        help_text="The first day every part can be used, or null if that is not known.",
    )
    start_date = serializers.DateField(allow_null=True, help_text="The first day of work.")
    production_days = serializers.IntegerField(
        allow_null=True, help_text="On how many days the job is worked on."
    )
    ship_date = serializers.DateField(
        allow_null=True,
        help_text="The earliest ship date. For a job with an unfixed compliance problem, the date "
        "it would have if the problem were fixed today; no work-center time is set aside for it.",
    )
    steps = StepDatesSerializer(
        many=True, help_text="When each routing step is done; empty if the job has no ship date."
    )
    reasons = serializers.ListField(child=serializers.CharField())
    lines = LineSerializer(many=True)


class ShortJobSerializer(serializers.Serializer):
    job_number = serializers.CharField()
    short_quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    status = serializers.ChoiceField(
        choices=[Job.Status.OPEN.value, Job.Status.RELEASED.value],
        help_text="A released job is on the shop floor; it has no verdict or coverage of its own.",
    )


class ShortageSerializer(serializers.Serializer):
    part = serializers.CharField()
    total_short = serializers.DecimalField(max_digits=12, decimal_places=3)
    lead_time_days = serializers.IntegerField()
    estimated_arrival = serializers.DateField(
        help_text="Estimate only, not a promise: the as-of date plus the lead time in calendar "
        "days, if the part were ordered then. Never used for a job's dates (D-146)."
    )
    most_urgent_priority = serializers.IntegerField()
    jobs = ShortJobSerializer(many=True)
    counted = SourceSerializer(
        many=True,
        help_text="Purchase-order lines and pending receipts that released and open jobs have "
        "already claimed, with the quantity claimed. Never stock.",
    )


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
        except coverage.NotOpen as exc:
            return _not_open(exc)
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
        except coverage.NotOpen as exc:
            return _not_open(exc)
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
    original_part = serializers.CharField(
        source="original_part.part_number", help_text="The part this request was made for."
    )
    erp_part = serializers.CharField(
        source="bom_line.part.part_number", help_text="The part the ERP lists on the line now."
    )
    substitute = serializers.CharField(source="substitute.part_number")
    reason = serializers.CharField()
    status = serializers.ChoiceField(choices=SubstitutionRequest.Status.choices)
    requested_by = serializers.CharField(source="requested_by.username")
    requested_at = serializers.DateTimeField()
    decided_by = serializers.CharField(source="decided_by.username", allow_null=True)
    decided_at = serializers.DateTimeField(allow_null=True)
    decision_reason = serializers.CharField(allow_blank=True)
    out_of_date = serializers.SerializerMethodField(
        help_text="The ERP has put a different part on the line, so this no longer applies. An "
        "approval that is out of date holds the job in review (D-173)."
    )
    retired_by = serializers.CharField(source="retired_by.username", allow_null=True)
    retired_at = serializers.DateTimeField(allow_null=True)
    retirement_reason = serializers.CharField(allow_blank=True)
    confirmed_part = serializers.CharField(
        source="confirmed_part.part_number",
        allow_null=True,
        help_text="The ERP's part an engineer confirmed when retiring the approval.",
    )

    def get_out_of_date(self, request_record) -> bool:
        return deviations.out_of_date(request_record)


class SubstitutionDetailSerializer(SubstitutionSerializer):
    before = JobVerdictSerializer(help_text="The job's verdict without this substitution.")
    after = JobVerdictSerializer(
        help_text="The job's verdict with it treated as approved; for an approval that is out of "
        "date, the verdict once the ERP's part is confirmed."
    )
    approval_refused_because = serializers.ListField(
        child=serializers.CharField(),
        help_text="Why approval would be refused now; empty if it would not be.",
    )
    confirmation_warnings = serializers.ListField(
        child=serializers.CharField(),
        help_text="For an approval that is out of date, how the ERP's part falls short of the "
        "original under R-09. A warning, not a refusal (D-197).",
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


class ConfirmErpPartSerializer(serializers.Serializer):
    erp_part = serializers.CharField(help_text="The ERP's part that the engineer was shown.")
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
    # Approving the request, or confirming the ERP's part, settles the line (D-196, D-198).
    settles = deviations.applies(request_record) or (
        request_record.status == SubstitutionRequest.Status.APPROVED
    )
    data = SubstitutionSerializer(request_record).data
    data["before"] = JobVerdictSerializer(verdict.job_verdict(
        job_number, as_of, deviations.without_request(request_record)
    )).data
    data["after"] = JobVerdictSerializer(verdict.job_verdict(
        job_number, as_of, deviations.with_request(request_record),
        settled_line=request_record.bom_line_id if settles else None,
    )).data
    data["approval_refused_because"] = workflow.refusal_reasons(request_record, as_of)
    data["confirmation_warnings"] = workflow.confirmation_warnings(request_record)
    return data


class JobVerdictView(APIView):
    @extend_schema(parameters=[AS_OF_PARAMETER], responses=JobVerdictResponse)
    def get(self, request, job_number):
        as_of = _as_of(request)
        try:
            result = verdict.job_verdict(job_number, as_of)
        except verdict.UnknownJob:
            raise NotFound(f"No job {job_number}.") from None
        except coverage.NotOpen as exc:
            return _not_open(exc)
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
        return Response(SubstitutionListResponse({"substitutions": workflow.requests()}).data)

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
        try:
            record = _workflow(lambda: workflow.get_request(request_id))
        except coverage.NotOpen as exc:
            return _not_open(exc)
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
        except coverage.NotOpen as exc:
            return _not_open(exc)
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


class ConfirmErpPartView(APIView):
    @extend_schema(
        parameters=[AS_OF_PARAMETER],
        request=ConfirmErpPartSerializer,
        responses={200: SubstitutionDetailSerializer, 409: RefusedSerializer},
    )
    def post(self, request, request_id):
        as_of = _as_of(request)
        body = ConfirmErpPartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            record = _workflow(lambda: workflow.confirm_erp_part(
                request.user, request_id, **body.validated_data
            ))
        except workflow.Conflict as exc:
            return _conflict(exc)
        except coverage.NotOpen as exc:
            return _not_open(exc)
        return Response(_detail(record, as_of))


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
    promised_date = serializers.DateField(
        help_text="When the supplier promised it, including any delivery update (D-118)."
    )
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


class DetailSerializer(serializers.Serializer):
    detail = serializers.CharField()


class DeliveryUpdateSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    message_id = serializers.CharField()
    sender = serializers.CharField()
    sent_at = serializers.DateTimeField(allow_null=True)
    received_at = serializers.DateTimeField()
    reference = serializers.CharField(help_text="The purchase-order line, as 'PO-41 line 1'.")
    event = serializers.CharField(help_text="shipped, new_date or arrived; blank if unreadable.")
    date = serializers.DateField(allow_null=True)
    result = serializers.ChoiceField(choices=DeliveryUpdate.Result.choices)
    reason = serializers.CharField(help_text="Why it was ignored or failed; blank if applied.")
    changes = JobChangeSerializer(
        many=True, help_text="Jobs whose ship date or verdict changed when it applied."
    )


class DeliveryStatusSerializer(serializers.Serializer):
    configured = serializers.BooleanField(help_text="Whether the shared secret is set.")
    last_received_at = serializers.DateTimeField(allow_null=True)
    applied = serializers.IntegerField()
    ignored = serializers.IntegerField()
    failed = serializers.IntegerField()


class DeliveryUpdatesResponse(serializers.Serializer):
    status = DeliveryStatusSerializer()
    failed = DeliveryUpdateSerializer(many=True, help_text="Every failed message, newest first.")
    recent = DeliveryUpdateSerializer(many=True, help_text="The latest 50 messages, newest first.")


def _update(record):
    code = http.HTTP_422_UNPROCESSABLE_ENTITY if record.result == "failed" else http.HTTP_200_OK
    return Response(DeliveryUpdateSerializer(record).data, status=code)


class IncomingDeliveryUpdateView(APIView):
    """Suppliers and carriers sign their messages instead of signing in (D-110)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        description="Receive one signed delivery update. Sign the exact body with HMAC-SHA256 "
        "and the shared secret, and send it as the X-Signature header 'sha256=<hex digest>'. "
        "A repeat of a message gets the first answer again.",
        parameters=[OpenApiParameter("X-Signature", str, OpenApiParameter.HEADER, required=True)],
        request=delivery_updates.MessageSerializer,
        responses={
            200: DeliveryUpdateSerializer,
            400: DetailSerializer,
            401: DetailSerializer,
            409: DetailSerializer,
            422: DeliveryUpdateSerializer,
            503: DetailSerializer,
        },
    )
    def post(self, request):
        try:
            record = delivery_updates.receive(request.body, request.headers.get("X-Signature"))
        except delivery_updates.NotSetUp as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_503_SERVICE_UNAVAILABLE)
        except delivery_updates.BadSignature as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_401_UNAUTHORIZED)
        except delivery_updates.Malformed as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        except delivery_updates.Conflict as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_409_CONFLICT)
        return _update(record)


class DeliveryUpdatesView(APIView):
    @extend_schema(responses=DeliveryUpdatesResponse)
    def get(self, request):
        return Response(DeliveryUpdatesResponse({
            "status": delivery_updates.status(),
            "failed": delivery_updates.failed(),
            "recent": delivery_updates.recent(),
        }).data)


class RetryDeliveryUpdateView(APIView):
    @extend_schema(
        description="A buyer tries a failed message again, for example after an import.",
        request=None,
        responses={200: DeliveryUpdateSerializer, 409: DetailSerializer},
    )
    def post(self, request, update_id):
        try:
            record = delivery_updates.retry(request.user, update_id)
        except workflow.NotAllowed as exc:
            raise PermissionDenied(str(exc)) from None
        except delivery_updates.Missing as exc:
            raise NotFound(str(exc)) from None
        except delivery_updates.Conflict as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_409_CONFLICT)
        return Response(DeliveryUpdateSerializer(record).data)


class CheckSerializer(serializers.Serializer):
    """Hours over the last 4 weeks (D-172)."""

    expected = serializers.DecimalField(max_digits=14, decimal_places=2)
    worked = serializers.DecimalField(max_digits=14, decimal_places=2)
    percent = serializers.DecimalField(
        max_digits=12, decimal_places=1, allow_null=True,
        help_text="How far the hours worked are above (or, if negative, below) the expected "
        "ones, rounded toward zero. Null if none were expected.",
    )
    warning = serializers.CharField(allow_null=True)


class WorkCenterSerializer(serializers.Serializer):
    name = serializers.CharField()
    people = serializers.IntegerField(
        allow_null=True, help_text="On the as-of date. Null if no capacity is recorded."
    )
    hours_per_person = serializers.DecimalField(
        max_digits=5, decimal_places=2, allow_null=True
    )
    routing_check = CheckSerializer(
        allow_null=True, help_text="Planned against real hours on the steps finished."
    )
    capacity_check = CheckSerializer(
        allow_null=True, help_text="Hours people were available against hours worked."
    )


class AddedDaysSerializer(serializers.Serializer):
    days = serializers.IntegerField()
    from_date = serializers.DateField(help_text="The first of the days; they count down from it.")
    reason = serializers.CharField()
    set_by = serializers.CharField(source="set_by.username")


class RunningOverSerializer(serializers.Serializer):
    job_number = serializers.CharField(source="step.job.job_number")
    sequence = serializers.IntegerField(source="step.sequence")
    work_center = serializers.CharField(source="step.work_center")
    routing_hours = serializers.DecimalField(
        source="step.hours", max_digits=8, decimal_places=2
    )
    hours_worked = serializers.DecimalField(max_digits=12, decimal_places=2)
    days_left = serializers.IntegerField(help_text="Working days the tool still allows for it.")
    added = AddedDaysSerializer(
        allow_null=True, help_text="What the production supervisor set, while it still counts."
    )


class WorkCentersResponse(serializers.Serializer):
    as_of = serializers.DateField()
    work_centers = WorkCenterSerializer(many=True)
    running_over = RunningOverSerializer(
        many=True, help_text="Steps on the floor that have used all their routing hours (D-166)."
    )


class WorkCentersView(APIView):
    @extend_schema(
        description="Each work center's people and hours, whether those numbers still match the "
        "hours worked, and the steps that have run over (Slice 22).",
        parameters=[AS_OF_PARAMETER],
        responses=WorkCentersResponse,
    )
    def get(self, request):
        as_of = _as_of(request)
        centers, running_over = work_centers.work_centers(as_of)
        return Response(WorkCentersResponse(
            {"as_of": as_of, "work_centers": centers, "running_over": running_over}
        ).data)


class SetAddedDaysSerializer(serializers.Serializer):
    job_number = serializers.CharField()
    sequence = serializers.IntegerField()
    days = serializers.IntegerField(help_text="Working days still needed, from the as-of date on.")
    reason = serializers.CharField(allow_blank=True)


class RunningOverView(APIView):
    @extend_schema(
        description="The production supervisor sets how many working days a step that has run "
        "over still needs (D-168).",
        parameters=[AS_OF_PARAMETER],
        request=SetAddedDaysSerializer,
        responses={201: RunningOverSerializer, 409: RefusedSerializer},
    )
    def post(self, request):
        as_of = _as_of(request)
        body = SetAddedDaysSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            row = _workflow(lambda: workflow.set_added_days(
                request.user, as_of=as_of, **body.validated_data
            ))
        except workflow.Conflict as exc:
            return _conflict(exc)
        return Response(RunningOverSerializer(row).data, status=http.HTTP_201_CREATED)


class LastImportResponse(serializers.Serializer):
    imported_at = serializers.DateTimeField(
        allow_null=True, help_text="Null if nothing has been imported."
    )


class LastImportView(APIView):
    @extend_schema(
        description="When the last successful import of the ERP's files was (Slice 24).",
        responses=LastImportResponse,
    )
    def get(self, request):
        last = ErpImport.objects.order_by("-pk").first()
        return Response(LastImportResponse({"imported_at": last and last.imported_at}).data)


class AuditView(APIView):
    @extend_schema(responses=AuditResponse)
    def get(self, request):
        return Response(AuditResponse({"events": AuditEvent.objects.all()}).data)
