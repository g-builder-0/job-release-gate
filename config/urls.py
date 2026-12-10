from django.urls import path
from drf_spectacular.views import SpectacularAPIView

from shop.api import AllCoverageView, JobCoverageView, ShortagesView

urlpatterns = [
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/coverage/", AllCoverageView.as_view(), name="coverage"),
    path("api/jobs/<str:job_number>/coverage/", JobCoverageView.as_view(), name="job-coverage"),
    path("api/shortages/", ShortagesView.as_view(), name="shortages"),
]
