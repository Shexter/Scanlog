"""Milestone M2 session+CSRF authentication, role groups, routing, and IDOR tests."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient, APIRequestFactory

from accounts.models import User
from accounts.permissions import (
    ClipObjectPermission,
    IsLearner,
    IsProgramDirector,
    IsReviewer,
)
from audit.models import AuditEvent
from scans.services import assign_least_loaded_reviewer
from tests.factories import ClipFactory, CohortFactory, ReviewFactory, UserFactory


@pytest.mark.django_db
def test_csrf_login_me_and_logout_flow_with_csrf_enforced() -> None:
    user = UserFactory(
        username="learner_one", password="secret-password-99", role=User.Role.LEARNER
    )
    client = APIClient(enforce_csrf_checks=True)

    # 1. Fetch CSRF cookie + token
    csrf_res = client.get("/api/auth/csrf/")
    assert csrf_res.status_code == 200
    csrf_token = csrf_res.json()["csrfToken"]
    assert csrf_token

    # 2. POST login without CSRF header is rejected (403)
    no_csrf_login = client.post(
        "/api/auth/login/",
        {"username": "learner_one", "password": "secret-password-99"},
        format="json",
    )
    assert no_csrf_login.status_code == 403

    # 3. POST login WITH X-CSRFToken succeeds, sets HttpOnly sessionid, and audits
    login_res = client.post(
        "/api/auth/login/",
        {"username": "learner_one", "password": "secret-password-99"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert login_res.status_code == 200
    assert login_res.json()["username"] == "learner_one"
    assert login_res.json()["role"] == User.Role.LEARNER
    assert client.cookies["sessionid"]["httponly"] is True
    assert AuditEvent.objects.filter(
        actor=user,
        action=AuditEvent.Action.USER_AUTHENTICATED,
    ).exists()

    # 4. GET /api/auth/me/ returns current user profile
    me_res = client.get("/api/auth/me/")
    assert me_res.status_code == 200
    assert me_res.json()["id"] == str(user.id)
    assert "learner" in me_res.json()["groups"]

    # Rotate token after login (Django rotates CSRF secret on login!)
    rotated_csrf = client.get("/api/auth/csrf/").json()["csrfToken"]

    # 5. POST /api/auth/logout/ without X-CSRFToken fails (403)
    bad_logout = client.post("/api/auth/logout/", format="json")
    assert bad_logout.status_code == 403

    # 6. POST /api/auth/logout/ with rotated token invalidates session
    ok_logout = client.post("/api/auth/logout/", format="json", HTTP_X_CSRFTOKEN=rotated_csrf)
    assert ok_logout.status_code == 204
    assert client.get("/api/auth/me/").status_code == 403


@pytest.mark.django_db
def test_role_permission_classes_require_matching_role_and_group() -> None:
    rf = APIRequestFactory()
    req = rf.get("/api/clips/")

    learner = UserFactory(role=User.Role.LEARNER)
    reviewer = UserFactory(role=User.Role.REVIEWER)
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)

    req.user = learner
    assert IsLearner().has_permission(req, None) is True  # type: ignore[arg-type]
    assert IsReviewer().has_permission(req, None) is False  # type: ignore[arg-type]
    assert IsProgramDirector().has_permission(req, None) is False  # type: ignore[arg-type]

    req.user = reviewer
    assert IsReviewer().has_permission(req, None) is True  # type: ignore[arg-type]

    req.user = director
    assert IsProgramDirector().has_permission(req, None) is True  # type: ignore[arg-type]


@pytest.mark.django_db
def test_learner_cannot_access_another_learners_clip_by_uuid() -> None:
    learner_a = UserFactory(role=User.Role.LEARNER)
    learner_b = UserFactory(role=User.Role.LEARNER)
    clip_a = ClipFactory(learner=learner_a)
    clip_b = ClipFactory(learner=learner_b)

    client = APIClient()
    client.force_authenticate(user=learner_a)

    # Own clip succeeds
    own_res = client.get(f"/api/clips/{clip_a.id}/")
    assert own_res.status_code == 200
    assert own_res.json()["id"] == str(clip_a.id)

    # Guessing Learner B's UUID fails (404 via queryset scoping)
    idor_res = client.get(f"/api/clips/{clip_b.id}/")
    assert idor_res.status_code == 404

    # List endpoint only includes Learner A's clip
    list_res = client.get("/api/clips/")
    assert list_res.status_code == 200
    returned_ids = [item["id"] for item in list_res.json()["results"]]
    assert returned_ids == [str(clip_a.id)]

    # Direct object-level permission check also denies Learner A on clip_b
    rf = APIRequestFactory()
    req = rf.get(f"/api/clips/{clip_b.id}/")
    req.user = learner_a
    assert ClipObjectPermission().has_object_permission(req, None, clip_b) is False  # type: ignore[arg-type]


@pytest.mark.django_db
def test_reviewer_can_only_access_assigned_clips_while_director_sees_all() -> None:
    reviewer_a = UserFactory(role=User.Role.REVIEWER)
    reviewer_b = UserFactory(role=User.Role.REVIEWER)
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)

    clip_for_a = ClipFactory(assigned_reviewer=reviewer_a)
    clip_for_b = ClipFactory(assigned_reviewer=reviewer_b)
    unassigned_clip = ClipFactory(assigned_reviewer=None)

    client = APIClient()
    client.force_authenticate(user=reviewer_a)

    assert client.get(f"/api/clips/{clip_for_a.id}/").status_code == 200
    assert client.get(f"/api/clips/{clip_for_b.id}/").status_code == 404
    assert client.get(f"/api/clips/{unassigned_clip.id}/").status_code == 404

    # Program Director can fetch all three
    client.force_authenticate(user=director)
    assert client.get(f"/api/clips/{clip_for_a.id}/").status_code == 200
    assert client.get(f"/api/clips/{clip_for_b.id}/").status_code == 200
    assert client.get(f"/api/clips/{unassigned_clip.id}/").status_code == 200


@pytest.mark.django_db
def test_assign_least_loaded_reviewer_picks_reviewer_with_fewest_open_clips() -> None:
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    learner = UserFactory(role=User.Role.LEARNER)
    busy_reviewer = UserFactory(role=User.Role.REVIEWER, username="reviewer_busy")
    free_reviewer = UserFactory(role=User.Role.REVIEWER, username="reviewer_free")

    cohort = CohortFactory(program_director=director)
    cohort.learners.add(learner)
    cohort.reviewers.add(busy_reviewer, free_reviewer)

    # Give busy_reviewer 2 open (unreviewed) clips, and free_reviewer 1 already-reviewed clip
    ClipFactory(cohort=cohort, assigned_reviewer=busy_reviewer)
    ClipFactory(cohort=cohort, assigned_reviewer=busy_reviewer)
    completed_clip = ClipFactory(cohort=cohort, assigned_reviewer=free_reviewer)
    ReviewFactory(clip=completed_clip, reviewer=free_reviewer)

    new_clip = ClipFactory(learner=learner, cohort=cohort, assigned_reviewer=None)
    assigned = assign_least_loaded_reviewer(new_clip)

    assert assigned == free_reviewer
    new_clip.refresh_from_db()
    assert new_clip.assigned_reviewer == free_reviewer
