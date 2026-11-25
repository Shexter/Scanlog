"""Milestone M1 domain model, invariant, factory, and admin registration tests."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib import admin
from django.core.exceptions import ValidationError

from accounts.models import Cohort, User
from audit.models import AuditEvent
from credentialing.models import CredentialingThreshold, Rubric, RubricCriterion, ScanType
from reviews.models import FeedbackNote, Review
from scans.models import Clip, RedactionBox
from tests.factories import (
    AuditEventFactory,
    ClipFactory,
    CohortFactory,
    CredentialingThresholdFactory,
    FeedbackNoteFactory,
    RedactionBoxFactory,
    ReviewFactory,
    RubricCriterionFactory,
    RubricFactory,
    ScanTypeFactory,
    UserFactory,
)


@pytest.mark.django_db
def test_user_role_syncs_with_django_group() -> None:
    reviewer = UserFactory(role=User.Role.REVIEWER)
    assert reviewer.role == User.Role.REVIEWER
    assert reviewer.is_reviewer is True
    assert reviewer.is_learner is False
    assert reviewer.groups.filter(name=User.Role.REVIEWER).exists()


@pytest.mark.django_db
def test_cohort_associates_learners_and_reviewers() -> None:
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    learner = UserFactory(role=User.Role.LEARNER)
    reviewer = UserFactory(role=User.Role.REVIEWER)
    cohort = CohortFactory(program_director=director)
    cohort.learners.add(learner)
    cohort.reviewers.add(reviewer)

    assert cohort.learners.count() == 1
    assert cohort.reviewers.count() == 1
    assert cohort.program_director == director


@pytest.mark.django_db
def test_new_clip_defaults_to_quarantined_and_validates_redaction_boxes() -> None:
    clip = ClipFactory()
    assert clip.redaction_status == Clip.RedactionStatus.QUARANTINED
    assert clip.pipeline_status == Clip.PipelineStatus.QUEUED
    assert clip.is_quarantined is True
    assert clip.counts_toward_credentialing is False

    valid_box = RedactionBoxFactory(clip=clip, x=0.1, y=0.05, width=0.4, height=0.08)
    valid_box.full_clean()

    invalid_box = RedactionBox(clip=clip, x=-0.1, y=0.2, width=0.5, height=1.2)
    with pytest.raises(ValidationError):
        invalid_box.full_clean()


@pytest.mark.django_db
def test_rubric_evaluation_and_credentialing_eligibility() -> None:
    scan_type = ScanTypeFactory(code="fast", name="FAST")
    CredentialingThresholdFactory(scan_type=scan_type, required_reviewed_scans=25)
    rubric = RubricFactory(scan_type=scan_type, min_passing_score=Decimal("3.50"))
    RubricCriterionFactory(rubric=rubric, slug="acquisition", label="Image Acquisition", order=1)
    RubricCriterionFactory(rubric=rubric, slug="quality", label="Image Quality", order=2)

    clip = ClipFactory(scan_type=scan_type)
    reviewer = UserFactory(role=User.Role.REVIEWER)

    review = ReviewFactory(
        clip=clip,
        reviewer=reviewer,
        scores={"acquisition": 4, "quality": 4},
    )
    assert review.average_score == Decimal("4.00")
    assert review.is_passing is True
    # Still quarantined -> MUST NOT count toward credentialing yet!
    assert clip.counts_toward_credentialing is False

    clip.redaction_status = Clip.RedactionStatus.CONFIRMED
    clip.save(update_fields=["redaction_status"])
    clip.refresh_from_db()
    assert clip.counts_toward_credentialing is True

    # Below-threshold review must not pass
    review.scores = {"acquisition": 2, "quality": 3}
    review.save()
    review.refresh_from_db()
    assert review.average_score == Decimal("2.50")
    assert review.is_passing is False
    assert clip.counts_toward_credentialing is False


@pytest.mark.django_db
def test_feedback_note_threading_at_timestamp() -> None:
    clip = ClipFactory()
    reviewer = UserFactory(role=User.Role.REVIEWER)
    learner = clip.learner

    root_note = FeedbackNoteFactory(
        clip=clip,
        author=reviewer,
        timestamp_ms=1450,
        body="Gain is slightly high in Morrison's pouch.",
    )
    reply_note = FeedbackNoteFactory(
        clip=clip,
        author=learner,
        parent=root_note,
        timestamp_ms=1450,
        body="Noted — will dial back far-field TGC next scan.",
    )
    assert list(root_note.replies.all()) == [reply_note]


@pytest.mark.django_db
def test_audit_event_is_strictly_append_only() -> None:
    event = AuditEventFactory(action=AuditEvent.Action.CLIP_UPLOADED, target_type="clip")

    event.action = AuditEvent.Action.CLIP_VIEWED
    with pytest.raises(ValidationError):
        event.save()

    with pytest.raises(ValidationError):
        event.delete()

    with pytest.raises(ValidationError):
        AuditEvent.objects.filter(pk=event.pk).delete()

    with pytest.raises(ValidationError):
        AuditEvent.objects.filter(pk=event.pk).update(target_type="tampered")


def test_core_models_registered_in_django_admin() -> None:
    for model in (
        User,
        Cohort,
        ScanType,
        Rubric,
        RubricCriterion,
        CredentialingThreshold,
        Clip,
        RedactionBox,
        Review,
        FeedbackNote,
        AuditEvent,
    ):
        assert model in admin.site._registry, f"{model.__name__} missing from Django admin"
