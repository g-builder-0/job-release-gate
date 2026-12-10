"""Read-only coverage endpoints (Slice 2, D-035). All data is synthetic."""

import datetime

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from shop import coverage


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
