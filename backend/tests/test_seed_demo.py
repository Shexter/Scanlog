"""Milestone M9 idempotent demo account & sample clip seeder tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command

from accounts.models import Cohort, User
from credentialing.models import ScanType
from scans.models import Clip


@pytest.mark.django_db
def test_seed_demo_command_is_idempotent_and_creates_three_roles(
    settings: Any,
    tmp_path: Path,
) -> None:
    settings.USE_S3 = False
    settings.MEDIA_ROOT = tmp_path
    settings.CELERY_TASK_ALWAYS_EAGER = True

    call_command("seed_demo")
    call_command("seed_demo")  # Second run must not duplicate!

    for username, role in [
        ("demo_learner", User.Role.LEARNER),
        ("demo_reviewer", User.Role.REVIEWER),
        ("demo_director", User.Role.PROGRAM_DIRECTOR),
    ]:
        user = User.objects.get(username=username)
        assert user.role == role
        assert user.has_role_group(role)
        assert user.check_password("scanlog-demo-2026!")

    assert Cohort.objects.count() == 1
    assert ScanType.objects.count() == 4
    assert Clip.objects.filter(redaction_status=Clip.RedactionStatus.QUARANTINED).count() == 1
    assert Clip.objects.filter(redaction_status=Clip.RedactionStatus.CONFIRMED).count() == 1
