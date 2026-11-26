"""Milestone M8 PDF logbook export, authorization, and audit event tests."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditEvent
from scans.models import Clip
from tests.factories import (
    ClipFactory,
    CredentialingThresholdFactory,
    ReviewFactory,
    RubricFactory,
    ScanTypeFactory,
    UserFactory,
)


@pytest.mark.django_db
def test_learner_exports_own_pdf_logbook_and_cannot_export_other_learner() -> None:
    learner_a = UserFactory(role=User.Role.LEARNER, username="learner_pdf_a")
    learner_b = UserFactory(role=User.Role.LEARNER, username="learner_pdf_b")
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    reviewer = UserFactory(role=User.Role.REVIEWER)

    fast = ScanTypeFactory(code="fast", name="FAST")
    CredentialingThresholdFactory(scan_type=fast, required_reviewed_scans=25)
    RubricFactory(scan_type=fast)

    clip = ClipFactory(
        learner=learner_a,
        scan_type=fast,
        redaction_status=Clip.RedactionStatus.CONFIRMED,
        pipeline_status=Clip.PipelineStatus.CONFIRMED,
    )
    ReviewFactory(clip=clip, reviewer=reviewer, scores={"acq": 4, "qual": 5})

    client = APIClient()
    client.force_authenticate(user=learner_a)

    res = client.get("/api/credentialing/logbook.pdf")
    assert res.status_code == 200
    assert res["Content-Type"] == "application/pdf"
    pdf_bytes = (
        b"".join(res.streaming_content) if hasattr(res, "streaming_content") else res.content
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 500

    assert AuditEvent.objects.filter(
        actor=learner_a,
        action=AuditEvent.Action.LOGBOOK_EXPORTED,
        target_id=str(learner_a.id),
    ).exists()

    # Learner A cannot export Learner B's PDF
    forbidden = client.get(f"/api/credentialing/logbook.pdf?learner={learner_b.id}")
    assert forbidden.status_code == 403

    # Program Director CAN export Learner A's PDF
    client.force_authenticate(user=director)
    dir_res = client.get(f"/api/credentialing/logbook.pdf?learner={learner_a.id}")
    assert dir_res.status_code == 200
    assert dir_res.content.startswith(b"%PDF-")
