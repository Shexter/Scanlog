from __future__ import annotations

from rest_framework.routers import DefaultRouter

from .views import ClipViewSet

router = DefaultRouter()
router.register("clips", ClipViewSet, basename="clip")

urlpatterns = router.urls
