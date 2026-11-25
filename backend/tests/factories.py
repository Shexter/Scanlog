"""Reusable factory_boy model factories for ScanLog backend tests."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import factory

from accounts.models import Cohort, User
from audit.models import AuditEvent
from credentialing.models import CredentialingThreshold, Rubric, RubricCriterion, ScanType
from reviews.models import FeedbackNote, Review
from scans.models import Clip, RedactionBox

if TYPE_CHECKING:

    class BaseModelFactory[T]:
        def __new__(cls, *args: Any, **kwargs: Any) -> T: ...  # type: ignore[misc]

        @classmethod
        def create(cls, **kwargs: Any) -> T: ...

        @classmethod
        def build(cls, **kwargs: Any) -> T: ...
else:

    class BaseModelFactory(factory.django.DjangoModelFactory):
        class Meta:
            abstract = True

        @classmethod
        def __class_getitem__(cls, _item: Any) -> Any:
            return cls


class UserFactory(BaseModelFactory[User]):
    class Meta:
        model = User
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"clinician_{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.org")
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    role = User.Role.LEARNER

    @classmethod
    def _create(cls, model_class: type[User], *args: Any, **kwargs: Any) -> User:
        raw_password = str(kwargs.pop("password", "test-pass-1234!"))
        user = model_class(**kwargs)
        user.set_password(raw_password)
        user.save()
        user.sync_role_group()
        return user


class CohortFactory(BaseModelFactory[Cohort]):
    class Meta:
        model = Cohort

    name = factory.Sequence(lambda n: f"EM POCUS Cohort {n}")
    slug = factory.Sequence(lambda n: f"em-pocus-cohort-{n}")
    program_director = factory.SubFactory(UserFactory, role=User.Role.PROGRAM_DIRECTOR)


class ScanTypeFactory(BaseModelFactory[ScanType]):
    class Meta:
        model = ScanType
        django_get_or_create = ("code",)

    code = factory.Sequence(lambda n: f"scan-type-{n}")
    name = factory.Sequence(lambda n: f"Scan Type {n}")
    description = "Synthetic training scan category."


class RubricFactory(BaseModelFactory[Rubric]):
    class Meta:
        model = Rubric

    scan_type = factory.SubFactory(ScanTypeFactory)
    title = factory.LazyAttribute(lambda o: f"{o.scan_type.name} QA Rubric")
    min_passing_score = Decimal("3.00")


class RubricCriterionFactory(BaseModelFactory[RubricCriterion]):
    class Meta:
        model = RubricCriterion

    rubric = factory.SubFactory(RubricFactory)
    slug = factory.Sequence(lambda n: f"criterion_{n}")
    label = factory.Sequence(lambda n: f"Criterion {n}")
    order = factory.Sequence(lambda n: n + 1)


class CredentialingThresholdFactory(BaseModelFactory[CredentialingThreshold]):
    class Meta:
        model = CredentialingThreshold

    scan_type = factory.SubFactory(ScanTypeFactory)
    required_reviewed_scans = 25
    is_illustrative_example = True


class ClipFactory(BaseModelFactory[Clip]):
    class Meta:
        model = Clip

    learner = factory.SubFactory(UserFactory, role=User.Role.LEARNER)
    scan_type = factory.SubFactory(ScanTypeFactory)
    original_filename = "sample_lung_clip.mp4"
    media_format = Clip.MediaFormat.MP4
    file_size_bytes = 245_760
    duration_ms = 3000
    frame_count = 90
    width = 640
    height = 480


class RedactionBoxFactory(BaseModelFactory[RedactionBox]):
    class Meta:
        model = RedactionBox

    clip = factory.SubFactory(ClipFactory)
    x = 0.05
    y = 0.02
    width = 0.45
    height = 0.08
    source = RedactionBox.Source.OCR
    confidence = 0.96


class ReviewFactory(BaseModelFactory[Review]):
    class Meta:
        model = Review

    clip = factory.SubFactory(ClipFactory)
    reviewer = factory.SubFactory(UserFactory, role=User.Role.REVIEWER)
    scores = factory.LazyFunction(lambda: {"acquisition": 4, "quality": 4, "interpretation": 4})
    overall_comment = "Clear pleural line and A-lines."


class FeedbackNoteFactory(BaseModelFactory[FeedbackNote]):
    class Meta:
        model = FeedbackNote

    clip = factory.SubFactory(ClipFactory)
    author = factory.SubFactory(UserFactory, role=User.Role.REVIEWER)
    timestamp_ms = 1200
    body = "Good probe stability here."


class AuditEventFactory(BaseModelFactory[AuditEvent]):
    class Meta:
        model = AuditEvent

    actor = factory.SubFactory(UserFactory)
    action = AuditEvent.Action.CLIP_UPLOADED
    target_type = "clip"
    target_id = factory.Sequence(lambda n: f"clip-{n}")
    metadata = factory.LazyFunction(dict)
