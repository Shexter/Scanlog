"""Unified DRF router mounting all ScanLog REST endpoints under `/api/`."""

from __future__ import annotations

from django.urls import path
from rest_framework.routers import DefaultRouter

from accounts.views import CohortViewSet, UserViewSet
from audit.views import AuditEventViewSet
from credentialing.views import ScanTypeViewSet, credentialing_progress_view
from scans.storage import signed_local_media_view
from scans.views import ClipViewSet

router = DefaultRouter()
router.register("clips", ClipViewSet, basename="clip")
router.register("scan-types", ScanTypeViewSet, basename="scan-type")
router.register("users", UserViewSet, basename="user")
router.register("cohorts", CohortViewSet, basename="cohort")
router.register("audit-events", AuditEventViewSet, basename="audit-event")

urlpatterns = [
    path("credentialing/progress/", credentialing_progress_view, name="credentialing-progress"),
    path("media/signed/", signed_local_media_view, name="signed-local-media"),
    *router.urls,
]
