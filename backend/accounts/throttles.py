"""Scoped DRF rate throttles for authentication and clip uploads."""

from __future__ import annotations

from django.conf import settings
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


def _lookup_scope_rate(scope: str | None) -> str | None:
    if not scope:
        return None
    rf_cfg = getattr(settings, "REST_FRAMEWORK", {})
    rates = rf_cfg.get("DEFAULT_THROTTLE_RATES", {})
    rate = rates.get(scope)
    return str(rate) if rate is not None else None


class LoginRateThrottle(AnonRateThrottle):
    """Rate-limit POST /api/auth/login/ by client IP across anonymous attempts."""

    scope = "login"

    def get_rate(self) -> str | None:
        # LEARN: DRF's SimpleRateThrottle binds THROTTLE_RATES once at class import time,
        # so reading settings dynamically keeps runtime/pytest overrides working cleanly.
        return _lookup_scope_rate(self.scope)


class UploadRateThrottle(UserRateThrottle):
    """Rate-limit POST /api/clips/ per authenticated Learner (or IP fallback)."""

    scope = "upload"

    def get_rate(self) -> str | None:
        return _lookup_scope_rate(self.scope)
