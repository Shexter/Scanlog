"""Explicit service helpers for recording append-only AuditEvent rows."""

from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from accounts.models import User

from .models import AuditEvent


def _extract_ip(request: HttpRequest | None) -> str | None:
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return str(forwarded).split(",")[0].strip()
    remote_addr = request.META.get("REMOTE_ADDR")
    return str(remote_addr) if remote_addr else None


def record_audit_event(
    *,
    actor: User | None,
    action: AuditEvent.Action | str,
    target_type: str,
    target_id: str,
    metadata: dict[str, Any] | None = None,
    request: HttpRequest | None = None,
) -> AuditEvent:
    """Persist an immutable AuditEvent entry."""
    return AuditEvent.objects.create(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        metadata=metadata or {},
        ip_address=_extract_ip(request),
    )
