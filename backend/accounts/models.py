"""User identity, role groups, and training Cohort models."""

from __future__ import annotations

import uuid

from django.contrib.auth.models import AbstractUser, Group
from django.db import models


class User(AbstractUser):
    """Custom UUID-keyed user carrying an explicit ScanLog training role."""

    class Role(models.TextChoices):
        LEARNER = "learner", "Learner"
        REVIEWER = "reviewer", "Reviewer"
        PROGRAM_DIRECTOR = "program_director", "Program Director"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(
        max_length=32,
        choices=Role.choices,
        default=Role.LEARNER,
        db_index=True,
    )

    @property
    def is_learner(self) -> bool:
        return self.role == self.Role.LEARNER

    @property
    def is_reviewer(self) -> bool:
        return self.role == self.Role.REVIEWER

    @property
    def is_program_director(self) -> bool:
        return self.role == self.Role.PROGRAM_DIRECTOR

    def sync_role_group(self) -> None:
        """Keep Django Group membership aligned with `self.role` without hidden signals."""
        role_names = set(self.Role.values)
        existing_role_groups = self.groups.filter(name__in=role_names)
        for grp in existing_role_groups:
            if grp.name != self.role:
                self.groups.remove(grp)
        target_group, _ = Group.objects.get_or_create(name=self.role)
        self.groups.add(target_group)

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"


class Cohort(models.Model):
    """Training cohort linking Learners to assigned Reviewers under a Program Director."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=128, unique=True)
    slug = models.SlugField(max_length=128, unique=True)
    program_director = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="directed_cohorts",
    )
    learners = models.ManyToManyField(
        User,
        related_name="learner_cohorts",
        blank=True,
    )
    reviewers = models.ManyToManyField(
        User,
        related_name="reviewer_cohorts",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
