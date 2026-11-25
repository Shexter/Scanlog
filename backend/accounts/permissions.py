"""Role-group and object-level DRF permission classes (ADR-0007)."""

from __future__ import annotations

from typing import Any

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from accounts.models import User
from scans.models import Clip


def _has_role_and_group(user: Any, role: User.Role) -> bool:
    if not isinstance(user, User):
        return False
    return user.has_role_group(role)


class IsLearner(BasePermission):
    """Allow access only to active Learners belonging to the `learner` group."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return _has_role_and_group(request.user, User.Role.LEARNER)


class IsReviewer(BasePermission):
    """Allow access only to active Reviewers belonging to the `reviewer` group."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return _has_role_and_group(request.user, User.Role.REVIEWER)


class IsProgramDirector(BasePermission):
    """Allow access only to active Program Directors belonging to `program_director`."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return _has_role_and_group(request.user, User.Role.PROGRAM_DIRECTOR)


class IsReviewerOrDirector(BasePermission):
    """Allow access to Reviewers or Program Directors (e.g. redaction confirmation)."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return _has_role_and_group(request.user, User.Role.REVIEWER) or _has_role_and_group(
            request.user, User.Role.PROGRAM_DIRECTOR
        )


class ClipObjectPermission(BasePermission):
    """Enforce strict per-role object isolation on `Clip` instances (ADR-0007).

    - Learner: read/create own clips only.
    - Reviewer: read/review ONLY clips assigned to them (`assigned_reviewer_id == user.id`).
    - Program Director: cohort-wide read and administrative management.
    """

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated and request.user.is_active)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        user = request.user
        if not isinstance(user, User) or not user.is_authenticated or not user.is_active:
            return False
        if not isinstance(obj, Clip):
            return False

        if _has_role_and_group(user, User.Role.PROGRAM_DIRECTOR):
            return True

        if _has_role_and_group(user, User.Role.REVIEWER):
            return bool(obj.assigned_reviewer_id == user.id)

        if _has_role_and_group(user, User.Role.LEARNER):
            if request.method in SAFE_METHODS:
                return bool(obj.learner_id == user.id)
            if getattr(view, "action", None) == "feedback_notes":
                return bool(obj.learner_id == user.id and not obj.is_quarantined)
            return False

        return False
