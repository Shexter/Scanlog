"""Milestone M3 DRF API, workflows, OpenAPI schema, and N+1 query-count tests."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditEvent
from scans.models import Clip
from tests.factories import (
    AuditEventFactory,
    ClipFactory,
    CohortFactory,
    CredentialingThresholdFactory,
    RedactionBoxFactory,
    ReviewFactory,
    RubricCriterionFactory,
    RubricFactory,
    ScanTypeFactory,
    UserFactory,
)


@pytest.mark.django_db
def test_clips_list_executes_constant_sql_queries_without_n_plus_one(
    django_assert_max_num_queries: Any,
) -> None:
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    scan_type = ScanTypeFactory(code="lung", name="Lung POCUS")
    reviewer = UserFactory(role=User.Role.REVIEWER)

    for i in range(12):
        learner = UserFactory(role=User.Role.LEARNER, username=f"n1_learner_{i}")
        clip = ClipFactory(learner=learner, scan_type=scan_type, assigned_reviewer=reviewer)
        RedactionBoxFactory(clip=clip)
        RedactionBoxFactory(clip=clip, x=0.2, y=0.8)
        ReviewFactory(clip=clip, reviewer=reviewer)

    client = APIClient()
    client.force_authenticate(user=director)

    # Warm group permission check outside or assert bounded queries (<= 5 even for 12 rich clips!)
    with django_assert_max_num_queries(5):
        res = client.get("/api/clips/?scan_type__code=lung")

    assert res.status_code == 200
    payload = res.json()
    assert payload["count"] == 12
    assert len(payload["results"]) == 12
    assert len(payload["results"][0]["redaction_boxes"]) == 2
    assert payload["results"][0]["review"]["is_passing"] is True


@pytest.mark.django_db
def test_scan_types_and_audit_events_list_execute_constant_queries(
    django_assert_max_num_queries: Any,
) -> None:
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    for code in ("fast", "cardiac", "ocular", "vascular"):
        st = ScanTypeFactory(code=code, name=code.upper())
        CredentialingThresholdFactory(scan_type=st, required_reviewed_scans=30)
        rubric = RubricFactory(scan_type=st)
        RubricCriterionFactory(rubric=rubric, slug="acq", label="Acquisition", order=1)
        RubricCriterionFactory(rubric=rubric, slug="interp", label="Interpretation", order=2)

    for i in range(10):
        AuditEventFactory(actor=director, target_id=f"clip-{i}")

    client = APIClient()
    client.force_authenticate(user=director)

    with django_assert_max_num_queries(4):
        st_res = client.get("/api/scan-types/")
    assert st_res.status_code == 200
    assert st_res.json()["count"] == 4
    assert len(st_res.json()["results"][0]["rubric"]["criteria"]) == 2

    with django_assert_max_num_queries(4):
        audit_res = client.get("/api/audit-events/")
    assert audit_res.status_code == 200
    assert audit_res.json()["count"] == 10


@pytest.mark.django_db
def test_redaction_boxes_update_and_human_confirmation_workflow() -> None:
    learner = UserFactory(role=User.Role.LEARNER)
    reviewer = UserFactory(role=User.Role.REVIEWER)
    other_reviewer = UserFactory(role=User.Role.REVIEWER)
    clip = ClipFactory(learner=learner, assigned_reviewer=reviewer)
    RedactionBoxFactory(clip=clip, x=0.1, y=0.1, width=0.3, height=0.05)

    client = APIClient()

    # Learner cannot update redactions or confirm own clip
    client.force_authenticate(user=learner)
    assert (
        client.put(
            f"/api/clips/{clip.id}/redactions/",
            {"boxes": [{"x": 0.05, "y": 0.05, "width": 0.4, "height": 0.08, "source": "manual"}]},
            format="json",
        ).status_code
        == 403
    )
    assert client.post(f"/api/clips/{clip.id}/confirm-redaction/").status_code == 403

    # Unassigned reviewer cannot confirm (404 via queryset isolation)
    client.force_authenticate(user=other_reviewer)
    assert client.post(f"/api/clips/{clip.id}/confirm-redaction/").status_code == 404

    # Assigned reviewer updates boxes and confirms redaction
    client.force_authenticate(user=reviewer)
    upd_res = client.put(
        f"/api/clips/{clip.id}/redactions/",
        {
            "boxes": [
                {"x": 0.02, "y": 0.01, "width": 0.5, "height": 0.07, "source": "ocr"},
                {"x": 0.70, "y": 0.01, "width": 0.25, "height": 0.06, "source": "manual"},
            ]
        },
        format="json",
    )
    assert upd_res.status_code == 200
    assert len(upd_res.json()["redaction_boxes"]) == 2

    confirm_res = client.post(f"/api/clips/{clip.id}/confirm-redaction/")
    assert confirm_res.status_code == 200
    clip.refresh_from_db()
    assert clip.redaction_status == Clip.RedactionStatus.CONFIRMED
    assert clip.redaction_confirmed_by == reviewer
    assert AuditEvent.objects.filter(
        actor=reviewer,
        action=AuditEvent.Action.REDACTION_CONFIRMED,
        target_id=str(clip.id),
    ).exists()


@pytest.mark.django_db
def test_rubric_review_feedback_threads_and_credentialing_progress() -> None:
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    learner = UserFactory(role=User.Role.LEARNER)
    reviewer = UserFactory(role=User.Role.REVIEWER)

    cohort = CohortFactory(program_director=director)
    cohort.learners.add(learner)
    cohort.reviewers.add(reviewer)

    fast = ScanTypeFactory(code="fast", name="FAST Exam")
    CredentialingThresholdFactory(scan_type=fast, required_reviewed_scans=10)
    rubric = RubricFactory(scan_type=fast, min_passing_score=Decimal("3.50"))
    RubricCriterionFactory(rubric=rubric, slug="acquisition", label="Image Acquisition", order=1)
    RubricCriterionFactory(rubric=rubric, slug="interpretation", label="Interpretation", order=2)

    client = APIClient()
    client.force_authenticate(user=learner)

    # Learner creates clip metadata -> auto-routed to cohort's reviewer
    create_res = client.post(
        "/api/clips/",
        {
            "scan_type": str(fast.id),
            "original_filename": "fast_ruq.mp4",
            "media_format": "mp4",
            "learner_notes": "RUQ hepatorenal view.",
        },
        format="json",
    )
    assert create_res.status_code == 201
    clip_id = create_res.json()["id"]
    assert create_res.json()["assigned_reviewer"] == str(reviewer.id)

    # Progress before confirmation/review: 0 confirmed_passing, 1 pending
    prog_before = client.get("/api/credentialing/progress/").json()
    fast_prog = next(p for p in prog_before if p["scan_type_code"] == "fast")
    assert fast_prog["confirmed_passing_count"] == 0
    assert fast_prog["pending_count"] == 1

    # Reviewer confirms redaction, submits passing review, and pins timestamped feedback
    client.force_authenticate(user=reviewer)
    assert client.post(f"/api/clips/{clip_id}/confirm-redaction/").status_code == 200

    # Unknown criterion slug must fail with 400
    bad_rev = client.post(
        f"/api/clips/{clip_id}/review/",
        {"scores": {"nonexistent_slug": 5}, "overall_comment": "Test"},
        format="json",
    )
    assert bad_rev.status_code == 400

    ok_rev = client.post(
        f"/api/clips/{clip_id}/review/",
        {
            "scores": {"acquisition": 4, "interpretation": 4},
            "overall_comment": "Crisp Morrison's pouch visualization.",
        },
        format="json",
    )
    assert ok_rev.status_code == 200
    assert ok_rev.json()["is_passing"] is True

    note_res = client.post(
        f"/api/clips/{clip_id}/feedback-notes/",
        {"timestamp_ms": 1800, "body": "Inferior pole of kidney clearly seen here."},
        format="json",
    )
    assert note_res.status_code == 201
    note_id = note_res.json()["id"]

    # Learner replies on their now-confirmed clip and sees incremented progress!
    client.force_authenticate(user=learner)
    reply_res = client.post(
        f"/api/clips/{clip_id}/feedback-notes/",
        {"timestamp_ms": 1800, "parent": note_id, "body": "Thanks for confirming!"},
        format="json",
    )
    assert reply_res.status_code == 201

    notes_list = client.get(f"/api/clips/{clip_id}/feedback-notes/").json()
    assert len(notes_list) == 1
    assert len(notes_list[0]["replies"]) == 1

    prog_after = client.get("/api/credentialing/progress/").json()
    fast_after = next(p for p in prog_after if p["scan_type_code"] == "fast")
    assert fast_after["confirmed_passing_count"] == 1
    assert fast_after["pending_count"] == 0
    assert fast_after["progress_pct"] == 10.0


@pytest.mark.django_db
def test_director_reassign_audit_log_protection_and_openapi_docs() -> None:
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    reviewer_1 = UserFactory(role=User.Role.REVIEWER, username="rev_alpha")
    reviewer_2 = UserFactory(role=User.Role.REVIEWER, username="rev_beta")
    learner = UserFactory(role=User.Role.LEARNER)
    clip = ClipFactory(learner=learner, assigned_reviewer=reviewer_1)

    client = APIClient()

    # Non-directors blocked from /api/audit-events/ and /api/clips/<id>/reassign/
    client.force_authenticate(user=reviewer_1)
    assert client.get("/api/audit-events/").status_code == 403
    assert (
        client.post(
            f"/api/clips/{clip.id}/reassign/",
            {"reviewer_id": str(reviewer_2.id)},
            format="json",
        ).status_code
        == 403
    )

    # Director reassigns clip and searches audit log
    client.force_authenticate(user=director)
    re_res = client.post(
        f"/api/clips/{clip.id}/reassign/",
        {"reviewer_id": str(reviewer_2.id)},
        format="json",
    )
    assert re_res.status_code == 200
    assert re_res.json()["assigned_reviewer"] == str(reviewer_2.id)

    audit_search = client.get(f"/api/audit-events/?action=clip.reassigned&search={clip.id}")
    assert audit_search.status_code == 200
    assert audit_search.json()["count"] == 1

    # OpenAPI schema and Swagger UI live at /api/schema/ and /api/docs/
    schema_res = client.get("/api/schema/?format=json")
    assert schema_res.status_code == 200
    assert "/api/clips/" in schema_res.json()["paths"]
    docs_res = client.get("/api/docs/")
    assert docs_res.status_code == 200
