from django.urls import path
from drf_spectacular.views import SpectacularAPIView

from shop.api import (
    AllComplianceView,
    AllCoverageView,
    AllVerdictsView,
    ApproveRuleView,
    ApproveSubstitutionView,
    AuditView,
    ConfirmErpPartView,
    DeliveryRisksView,
    DeliveryUpdatesView,
    IncomingDeliveryUpdateView,
    JobComplianceView,
    JobCoverageView,
    JobVerdictView,
    LastImportView,
    RejectSubstitutionView,
    RetryDeliveryUpdateView,
    RulesView,
    ShortagesView,
    SubstitutionsView,
    SubstitutionView,
    WhatIfView,
)
from shop.session import SessionView

urlpatterns = [
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/session/", SessionView.as_view(), name="session"),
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
    path("api/rules/<str:rule_id>/approve/", ApproveRuleView.as_view(), name="approve-rule"),
    path("api/verdicts/", AllVerdictsView.as_view(), name="verdicts"),
    path("api/jobs/<str:job_number>/verdict/", JobVerdictView.as_view(), name="job-verdict"),
    path("api/substitutions/", SubstitutionsView.as_view(), name="substitutions"),
    path("api/substitutions/<int:request_id>/", SubstitutionView.as_view(), name="substitution"),
    path(
        "api/substitutions/<int:request_id>/approve/",
        ApproveSubstitutionView.as_view(),
        name="approve-substitution",
    ),
    path(
        "api/substitutions/<int:request_id>/reject/",
        RejectSubstitutionView.as_view(),
        name="reject-substitution",
    ),
    path(
        "api/substitutions/<int:request_id>/confirm-erp-part/",
        ConfirmErpPartView.as_view(),
        name="confirm-erp-part",
    ),
    path("api/delivery-risks/", DeliveryRisksView.as_view(), name="delivery-risks"),
    path("api/what-if/", WhatIfView.as_view(), name="what-if"),
    path("api/delivery-updates/", DeliveryUpdatesView.as_view(), name="delivery-updates"),
    path(
        "api/delivery-updates/incoming/",
        IncomingDeliveryUpdateView.as_view(),
        name="incoming-delivery-update",
    ),
    path(
        "api/delivery-updates/<int:update_id>/retry/",
        RetryDeliveryUpdateView.as_view(),
        name="retry-delivery-update",
    ),
    path("api/last-import/", LastImportView.as_view(), name="last-import"),
    path("api/audit/", AuditView.as_view(), name="audit"),
]
