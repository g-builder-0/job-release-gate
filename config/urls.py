from django.urls import path
from drf_spectacular.views import SpectacularAPIView

from shop.api import (
    AllComplianceView,
    AllCoverageView,
    JobComplianceView,
    JobCoverageView,
    RulesView,
    ShortagesView,
)

urlpatterns = [
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/coverage/", AllCoverageView.as_view(), name="coverage"),
    path("api/jobs/<str:job_number>/coverage/", JobCoverageView.as_view(), name="job-coverage"),
    path("api/shortages/", ShortagesView.as_view(), name="shortages"),
    path("api/compliance/", AllComplianceView.as_view(), name="compliance"),
    path(
        "api/jobs/<str:job_number>/compliance/",
        JobComplianceView.as_view(),
        name="job-compliance",
    ),
    path("api/rules/", RulesView.as_view(), name="rules"),
]
