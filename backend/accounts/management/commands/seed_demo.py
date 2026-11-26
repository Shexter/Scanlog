"""Idempotent demo persona, scan-type rubric, and synthetic clip seeder."""

from __future__ import annotations

import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFont

from accounts.models import Cohort, User
from credentialing.models import CredentialingThreshold, Rubric, RubricCriterion, ScanType
from reviews.services import create_feedback_note, submit_clip_review
from scans.media import render_frames_to_mp4
from scans.models import Clip
from scans.services import confirm_clip_redaction, create_clip_submission
from scans.tasks import enqueue_deid_pipeline

DEMO_PASSWORD = "scanlog-demo-2026!"


def _build_demo_mp4(*, with_phi_banner: bool) -> bytes:
    rng = np.random.default_rng(2026)
    font = ImageFont.load_default(size=16)
    frames: list[np.ndarray] = []
    for i in range(12):
        canvas = np.full((480, 640, 3), 14, dtype=np.uint8)
        speckle = rng.integers(40, 145, size=(280, 380), dtype=np.uint8)
        dy = (i % 4) - 2
        canvas[100 + dy : 380 + dy, 130:510, 0] = speckle
        canvas[100 + dy : 380 + dy, 130:510, 1] = speckle
        canvas[100 + dy : 380 + dy, 130:510, 2] = speckle
        if with_phi_banner:
            img = Image.fromarray(canvas)
            draw = ImageDraw.Draw(img)
            draw.text((20, 16), "PT: DEMO SYNTHETIC  MRN 5501928", fill=(238, 238, 238), font=font)
            draw.text((20, 40), "DOB 1990-05-19  UBC POCUS", fill=(210, 210, 210), font=font)
            canvas = np.asarray(img, dtype=np.uint8)
        frames.append(canvas)

    with tempfile.TemporaryDirectory() as tmpdir:
        mp4_path = Path(tmpdir) / "seed.mp4"
        render_frames_to_mp4(frames, mp4_path, fps=10)
        return mp4_path.read_bytes()


class Command(BaseCommand):
    help = (
        "Seed idempotent ScanLog demo accounts (learner, reviewer, director), rubrics, and clips."
    )

    def handle(self, *args: Any, **options: Any) -> None:
        users: dict[str, User] = {}
        specs = [
            ("demo_director", "Dana", "Chen", User.Role.PROGRAM_DIRECTOR),
            ("demo_reviewer", "Raj", "Patel", User.Role.REVIEWER),
            ("demo_learner", "Maya", "Lin", User.Role.LEARNER),
        ]
        for username, first, last, role in specs:
            user, _ = User.objects.update_or_create(
                username=username,
                defaults={
                    "email": f"{username}@scanlog.example.org",
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "is_active": True,
                },
            )
            user.set_password(DEMO_PASSWORD)
            user.save()
            user.sync_role_group()
            users[username] = user

        cohort, _ = Cohort.objects.update_or_create(
            slug="ubc-em-pocus-2026",
            defaults={
                "name": "UBC EM POCUS 2026–2027",
                "program_director": users["demo_director"],
            },
        )
        cohort.learners.add(users["demo_learner"])
        cohort.reviewers.add(users["demo_reviewer"])

        scan_defs = [
            ("fast", "FAST Exam", 25),
            ("lung", "Lung POCUS", 25),
            ("cardiac", "Focused Cardiac", 30),
            ("ocular", "Ocular Ultrasound", 15),
        ]
        scan_types: dict[str, ScanType] = {}
        for code, name, target in scan_defs:
            st, _ = ScanType.objects.update_or_create(
                code=code,
                defaults={"name": name, "is_active": True},
            )
            CredentialingThreshold.objects.update_or_create(
                scan_type=st,
                defaults={
                    "required_reviewed_scans": target,
                    "is_illustrative_example": True,
                },
            )
            rubric, _ = Rubric.objects.update_or_create(
                scan_type=st,
                defaults={"title": f"{name} QA Rubric", "min_passing_score": Decimal("3.00")},
            )
            for order, (slug, label) in enumerate(
                [
                    ("acquisition", "Image Acquisition"),
                    ("quality", "Image Quality & Depth/Gain"),
                    ("interpretation", "Clinical Interpretation"),
                ],
                start=1,
            ):
                RubricCriterion.objects.update_or_create(
                    rubric=rubric,
                    slug=slug,
                    defaults={"label": label, "order": order},
                )
            scan_types[code] = st

        # 1. Confirmed + scored Lung POCUS demo clip
        if not Clip.objects.filter(
            learner=users["demo_learner"],
            original_filename="demo_confirmed_lung_sliding.mp4",
        ).exists():
            clean_bytes = _build_demo_mp4(with_phi_banner=False)
            clip_done = create_clip_submission(
                learner=users["demo_learner"],
                validated_data={
                    "scan_type": scan_types["lung"],
                    "original_filename": "demo_confirmed_lung_sliding.mp4",
                    "media_format": Clip.MediaFormat.MP4,
                    "learner_notes": "Anterior R2 intercostal space, linear transducer.",
                    "file": SimpleUploadedFile(
                        "demo_confirmed_lung_sliding.mp4",
                        clean_bytes,
                        content_type="video/mp4",
                    ),
                },
            )
            enqueue_deid_pipeline(str(clip_done.id))
            clip_done.refresh_from_db()
            confirm_clip_redaction(clip=clip_done, actor=users["demo_reviewer"])
            submit_clip_review(
                clip=clip_done,
                reviewer=users["demo_reviewer"],
                scores={"acquisition": 4, "quality": 4, "interpretation": 5},
                overall_comment="Clear bat sign, pleural line, and A-lines.",
            )
            create_feedback_note(
                clip=clip_done,
                author=users["demo_reviewer"],
                timestamp_ms=400,
                body="Great pleural line centering at 400ms.",
            )

        # 2. Quarantined FAST clip with synthetic burned-in PHI awaiting Reviewer confirmation
        if not Clip.objects.filter(
            learner=users["demo_learner"],
            original_filename="demo_quarantined_fast_ruq.mp4",
        ).exists():
            phi_bytes = _build_demo_mp4(with_phi_banner=True)
            clip_quarantined = create_clip_submission(
                learner=users["demo_learner"],
                validated_data={
                    "scan_type": scan_types["fast"],
                    "original_filename": "demo_quarantined_fast_ruq.mp4",
                    "media_format": Clip.MediaFormat.MP4,
                    "learner_notes": "RUQ hepatorenal recess sweep.",
                    "file": SimpleUploadedFile(
                        "demo_quarantined_fast_ruq.mp4",
                        phi_bytes,
                        content_type="video/mp4",
                    ),
                },
            )
            enqueue_deid_pipeline(str(clip_quarantined.id))

        self.stdout.write(self.style.SUCCESS("Seeded ScanLog demo accounts, rubrics, and clips."))
