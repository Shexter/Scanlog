"""Explicit Clip visibility scoping and least-loaded Reviewer routing services."""

from __future__ import annotations

from django.db.models import Count, Q, QuerySet

from accounts.models import Cohort, User
from scans.models import Clip


def visible_clips_for(user: User) -> QuerySet[Clip]:
    """Return the base QuerySet of Clips `user` is permitted to see (ADR-0007)."""
    base = Clip.objects.select_related(
        "learner",
        "scan_type",
        "cohort",
        "assigned_reviewer",
        "review",
    )
    if not user.is_authenticated or not user.is_active:
        return base.none()

    if user.is_program_director and user.groups.filter(name=User.Role.PROGRAM_DIRECTOR).exists():
        return base

    if user.is_reviewer and user.groups.filter(name=User.Role.REVIEWER).exists():
        return base.filter(assigned_reviewer=user)

    if user.is_learner and user.groups.filter(name=User.Role.LEARNER).exists():
        return base.filter(learner=user)

    return base.none()


def assign_least_loaded_reviewer(clip: Clip) -> User | None:
    """Assign the active Reviewer in the Clip's Cohort with the fewest open clips."""
    cohort: Cohort | None = clip.cohort
    if cohort is None:
        cohort = clip.learner.learner_cohorts.order_by("created_at").first()
        if cohort is not None:
            clip.cohort = cohort

    if cohort is None:
        return None

    # Open workload = assigned clips that do not yet have a completed Review row.
    candidate = (
        cohort.reviewers.filter(is_active=True, role=User.Role.REVIEWER)
        .annotate(
            open_queue_count=Count(
                "assigned_clips",
                filter=Q(assigned_clips__review__isnull=True),
            )
        )
        .order_by("open_queue_count", "username")
        .first()
    )
    if candidate is not None:
        clip.assigned_reviewer = candidate
        clip.save(update_fields=["cohort", "assigned_reviewer", "updated_at"])
    elif clip.cohort_id is not None:
        clip.save(update_fields=["cohort", "updated_at"])
    return candidate
