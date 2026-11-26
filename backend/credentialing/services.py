"""Explicit services for credentialing progress aggregation and threshold updates."""

from __future__ import annotations

from typing import Any

from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpRequest

from accounts.models import User
from audit.models import AuditEvent
from audit.services import record_audit_event
from scans.models import Clip

from .models import CredentialingThreshold, Rubric, RubricCriterion, ScanType

SCAN_TYPES_LIST_CACHE_KEY = "scanlog:scan_types:list:v1"


def compute_learner_progress(learner: User) -> list[dict[str, Any]]:
    """Aggregate per-ScanType progress for `learner` in constant SQL queries."""
    scan_types = (
        ScanType.objects.filter(is_active=True)
        .select_related("threshold")
        .annotate(
            confirmed_passing_count=Count(
                "clips",
                filter=Q(
                    clips__learner=learner,
                    clips__redaction_status=Clip.RedactionStatus.CONFIRMED,
                    clips__review__is_passing=True,
                ),
            ),
            needs_work_count=Count(
                "clips",
                filter=Q(
                    clips__learner=learner,
                    clips__redaction_status=Clip.RedactionStatus.CONFIRMED,
                    clips__review__is_passing=False,
                ),
            ),
            pending_count=Count(
                "clips",
                filter=Q(clips__learner=learner)
                & (
                    ~Q(clips__redaction_status=Clip.RedactionStatus.CONFIRMED)
                    | Q(clips__review__isnull=True)
                ),
            ),
        )
        .order_by("name")
    )

    items: list[dict[str, Any]] = []
    for st in scan_types:
        threshold = getattr(st, "threshold", None)
        target = threshold.required_reviewed_scans if threshold is not None else 25
        is_example = threshold.is_illustrative_example if threshold is not None else True
        disclaimer = (
            threshold.disclaimer_note
            if threshold is not None
            else "Illustrative training example only — not official credentialing requirements."
        )
        passed = int(st.confirmed_passing_count)
        pct = round(min(100.0, (passed / target) * 100.0), 1) if target > 0 else 100.0
        items.append(
            {
                "scan_type_id": st.id,
                "scan_type_code": st.code,
                "scan_type_name": st.name,
                "required_reviewed_scans": target,
                "is_illustrative_example": is_example,
                "disclaimer_note": disclaimer,
                "confirmed_passing_count": passed,
                "pending_count": int(st.pending_count),
                "needs_work_count": int(st.needs_work_count),
                "progress_pct": pct,
            }
        )
    return items


@transaction.atomic
def upsert_scan_type_config(
    *,
    actor: User,
    scan_type: ScanType | None,
    validated_data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ScanType:
    """Create or update a ScanType along with nested Rubric, Criteria, and Threshold."""
    rubric_data = validated_data.pop("rubric", None)
    threshold_data = validated_data.pop("threshold", None)

    if scan_type is None:
        scan_type = ScanType.objects.create(**validated_data)
    else:
        for attr, val in validated_data.items():
            setattr(scan_type, attr, val)
        scan_type.save()

    if threshold_data is not None:
        CredentialingThreshold.objects.update_or_create(
            scan_type=scan_type,
            defaults=threshold_data,
        )
        record_audit_event(
            actor=actor,
            action=AuditEvent.Action.THRESHOLD_UPDATED,
            target_type="scan_type",
            target_id=str(scan_type.id),
            metadata={"code": scan_type.code, **threshold_data},
            request=request,
        )

    if rubric_data is not None:
        criteria_data = rubric_data.pop("criteria", None)
        rubric, _ = Rubric.objects.update_or_create(
            scan_type=scan_type,
            defaults=rubric_data,
        )
        if criteria_data is not None:
            rubric.criteria.all().delete()
            RubricCriterion.objects.bulk_create(
                [RubricCriterion(rubric=rubric, **item) for item in criteria_data]
            )

    cache.delete(SCAN_TYPES_LIST_CACHE_KEY)
    return scan_type
