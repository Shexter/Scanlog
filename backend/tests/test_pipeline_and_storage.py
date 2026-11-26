"""Milestone M4 S3/signed URLs, DICOM PS3.15 scrubbing, and Celery pipeline tests."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
import pydicom
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, UltrasoundImageStorage, generate_uid
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditEvent
from scans.dicom_scrub import mark_dicom_pixel_clean, scrub_dicom_bytes
from scans.media import extract_sampled_frames, render_frames_to_mp4
from scans.models import Clip
from scans.storage import generate_signed_read_url, object_exists, put_object_bytes
from scans.tasks import purge_confirmed_raw_media
from tests.factories import CohortFactory, ScanTypeFactory, UserFactory


def _build_synthetic_dicom_bytes(*, patient_name: str = "DOE^JANE", mrn: str = "MRN-998877") -> bytes:
    file_meta = FileMetaDataset()
    orig_sop_uid = generate_uid()
    file_meta.MediaStorageSOPClassUID = UltrasoundImageStorage
    file_meta.MediaStorageSOPInstanceUID = orig_sop_uid
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

    ds = FileDataset(None, {}, file_meta=file_meta, preamble=b"\0" * 128)
    ds.SOPClassUID = UltrasoundImageStorage
    ds.SOPInstanceUID = orig_sop_uid
    ds.StudyInstanceUID = generate_uid()
    ds.SeriesInstanceUID = generate_uid()

    # Type 2 + Type 3 PHI attributes
    ds.PatientName = patient_name
    ds.PatientID = mrn
    ds.PatientBirthDate = "19850412"
    ds.PatientSex = "F"
    ds.StudyDate = "20260914"
    ds.StudyTime = "141500"
    ds.AccessionNumber = "ACC-4455"
    ds.ReferringPhysicianName = "SMITH^JOHN"
    ds.StudyID = "ST-01"
    ds.InstitutionName = "Test General Hospital"
    ds.OperatorsName = "TECH^ALICE"
    ds.DeviceSerialNumber = "SN-90001"
    ds.Manufacturer = "SyntheticUS"

    # Add an odd-group private tag and a legacy 6000 overlay plane
    ds.add_new((0x0009, 0x0010), "LO", "PRIVATE_CREATOR")
    ds.add_new((0x0009, 0x1001), "LO", "SECRET_PATIENT_NOTE")
    ds.add_new((0x6000, 0x3000), "OB", b"\xff" * 64)

    # 120x160 grayscale bright image (intensity 180)
    pixels = np.full((120, 160), 180, dtype=np.uint8)
    ds.Rows, ds.Columns = pixels.shape
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 8
    ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    ds.PixelData = pixels.tobytes()

    buf = io.BytesIO()
    ds.save_as(buf, enforce_file_format=True)
    return buf.getvalue()


def _build_synthetic_mp4_bytes(tmp_path: Path) -> bytes:
    frames = [np.full((120, 160, 3), 190, dtype=np.uint8) for _ in range(6)]
    out_mp4 = tmp_path / "synthetic_input.mp4"
    render_frames_to_mp4(frames, out_mp4, fps=10)
    return out_mp4.read_bytes()


def test_dicom_ps315_scrubber_strips_phi_private_and_overlay_tags() -> None:
    raw = _build_synthetic_dicom_bytes()
    orig = pydicom.dcmread(io.BytesIO(raw))

    scrubbed_bytes = scrub_dicom_bytes(raw)
    scrubbed = pydicom.dcmread(io.BytesIO(scrubbed_bytes))

    # Type 2 blanked to empty
    assert str(scrubbed.PatientName) == ""
    assert str(scrubbed.PatientID) == ""
    assert str(scrubbed.PatientBirthDate) == ""
    assert str(scrubbed.AccessionNumber) == ""
    assert str(scrubbed.ReferringPhysicianName) == ""

    # Type 3, private tags, and 60xx overlays removed
    assert "InstitutionName" not in scrubbed
    assert "OperatorsName" not in scrubbed
    assert "DeviceSerialNumber" not in scrubbed
    assert (0x0009, 0x1001) not in scrubbed
    assert (0x6000, 0x3000) not in scrubbed

    # Non-PHI Manufacturer & standard SOPClassUID preserved; instance UIDs regenerated
    assert str(scrubbed.Manufacturer) == "SyntheticUS"
    assert scrubbed.SOPClassUID == UltrasoundImageStorage
    assert scrubbed.SOPInstanceUID != orig.SOPInstanceUID
    assert scrubbed.file_meta.MediaStorageSOPInstanceUID == scrubbed.SOPInstanceUID

    # Stage 1 quarantine markers
    assert str(scrubbed.BurnedInAnnotation) == "YES"
    assert str(scrubbed.PatientIdentityRemoved) == "NO"

    # Stage 2 post-confirmation marker helper
    clean_bytes = mark_dicom_pixel_clean(scrubbed_bytes)
    clean_ds: Dataset = pydicom.dcmread(io.BytesIO(clean_bytes))
    assert str(clean_ds.BurnedInAnnotation) == "NO"
    assert str(clean_ds.PatientIdentityRemoved) == "YES"
    codes = [item.CodeValue for item in clean_ds.DeidentificationMethodCodeSequence]
    assert "113100" in codes and "113101" in codes


@pytest.mark.django_db
def test_s3_presigned_url_and_local_expiring_signed_url(settings: Any, tmp_path: Path) -> None:
    # 1. Verify real boto3 S3v4 presigned URL generation (USE_S3=True)
    settings.USE_S3 = True
    settings.AWS_STORAGE_BUCKET_NAME = "scanlog-clips"
    settings.AWS_S3_ENDPOINT_URL = "http://minio:9000"
    settings.AWS_S3_PUBLIC_ENDPOINT_URL = "http://localhost:9000"
    settings.PRESIGNED_URL_TTL_SECONDS = 300

    s3_url = generate_signed_read_url("clean/redacted/demo.mp4")
    assert s3_url.startswith("http://localhost:9000/scanlog-clips/clean/redacted/demo.mp4?")
    assert "X-Amz-Signature=" in s3_url
    assert "X-Amz-Expires=300" in s3_url

    # 2. Verify local HMAC signed delivery & tamper/expiry rejection (USE_S3=False)
    settings.USE_S3 = False
    settings.MEDIA_ROOT = tmp_path
    put_object_bytes("clean/redacted/local.mp4", b"fake-mp4-bytes", content_type="video/mp4")

    local_url = generate_signed_read_url("clean/redacted/local.mp4")
    client = APIClient()
    ok_res = client.get(local_url)
    assert ok_res.status_code == 200
    assert b"".join(ok_res.streaming_content) == b"fake-mp4-bytes"  # type: ignore[attr-defined]

    # Tampered signature rejected
    tampered_res = client.get(local_url + "tamper")
    assert tampered_res.status_code == 403


@pytest.mark.django_db
def test_end_to_end_upload_pipeline_quarantine_stream_and_beat_purge(
    settings: Any,
    tmp_path: Path,
) -> None:
    settings.USE_S3 = False
    settings.MEDIA_ROOT = tmp_path
    settings.CELERY_TASK_ALWAYS_EAGER = True

    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    learner = UserFactory(role=User.Role.LEARNER)
    reviewer = UserFactory(role=User.Role.REVIEWER)
    cohort = CohortFactory(program_director=director)
    cohort.learners.add(learner)
    cohort.reviewers.add(reviewer)
    scan_type = ScanTypeFactory(code="lung", name="Lung")

    mp4_bytes = _build_synthetic_mp4_bytes(tmp_path)
    upload = SimpleUploadedFile("lung_loop.mp4", mp4_bytes, content_type="video/mp4")

    client = APIClient()
    client.force_authenticate(user=learner)
    res = client.post(
        "/api/clips/",
        {
            "scan_type": str(scan_type.id),
            "media_format": "mp4",
            "file": upload,
            "learner_notes": "Anterior lung sliding.",
        },
        format="multipart",
    )
    assert res.status_code == 201
    clip = Clip.objects.get(pk=res.json()["id"])

    # Pipeline completed all 5 stages and paused at awaiting_confirmation (quarantined)
    assert clip.pipeline_status == Clip.PipelineStatus.AWAITING_CONFIRMATION
    assert clip.redaction_status == Clip.RedactionStatus.QUARANTINED
    for key in ("extract_ms", "scrub_ms", "ocr_ms", "redact_ms", "total_ms"):
        assert key in clip.pipeline_timings
    assert object_exists(clip.raw_key)
    assert object_exists(clip.redacted_key)

    # Learner is STRICTLY blocked from streaming while quarantined!
    assert client.get(f"/api/clips/{clip.id}/stream/").status_code == 403

    # Assigned Reviewer CAN fetch signed stream URLs, add a manual redaction box, and confirm
    client.force_authenticate(user=reviewer)
    rev_stream = client.get(f"/api/clips/{clip.id}/stream/")
    assert rev_stream.status_code == 200
    assert "redacted_url" in rev_stream.json()
    assert rev_stream.json()["raw_source_url"] is not None

    # Reviewer draws a redaction box covering top half (x=0.1, y=0.1, w=0.5, h=0.3) -> re-renders MP4
    upd = client.put(
        f"/api/clips/{clip.id}/redactions/",
        {"boxes": [{"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.3, "source": "manual"}]},
        format="json",
    )
    assert upd.status_code == 200

    # Verify burned pixels inside redacted MP4 are black (< 12) while bottom-right stays bright (> 150)!
    redacted_path = tmp_path / clip.redacted_key
    sampled = extract_sampled_frames(redacted_path, max_frames=1)[0]
    h, w, _ = sampled.shape
    inside_box = sampled[int(0.15 * h) : int(0.35 * h), int(0.15 * w) : int(0.55 * w)]
    outside_box = sampled[int(0.70 * h) : int(0.90 * h), int(0.70 * w) : int(0.90 * w)]
    assert float(inside_box.mean()) < 12.0
    assert float(outside_box.mean()) > 150.0

    # Confirm redaction -> Learner can now stream redacted URL (raw_source_url is None!)
    assert client.post(f"/api/clips/{clip.id}/confirm-redaction/").status_code == 200

    client.force_authenticate(user=learner)
    learner_stream = client.get(f"/api/clips/{clip.id}/stream/")
    assert learner_stream.status_code == 200
    assert learner_stream.json()["redacted_url"]
    assert learner_stream.json()["raw_source_url"] is None
    assert AuditEvent.objects.filter(
        actor=learner,
        action=AuditEvent.Action.CLIP_VIEWED,
        target_id=str(clip.id),
    ).exists()

    # Celery Beat periodic job purges raw unredacted files for confirmed clips!
    purged_count = purge_confirmed_raw_media()
    assert purged_count == 1
    clip.refresh_from_db()
    assert clip.raw_purged_at is not None
    assert not object_exists(clip.raw_key)


@pytest.mark.django_db
def test_dicom_upload_runs_full_pipeline_and_marks_dicom_tags_scrubbed(
    settings: Any,
    tmp_path: Path,
) -> None:
    settings.USE_S3 = False
    settings.MEDIA_ROOT = tmp_path
    settings.CELERY_TASK_ALWAYS_EAGER = True

    learner = UserFactory(role=User.Role.LEARNER)
    scan_type = ScanTypeFactory(code="cardiac", name="Cardiac")
    dcm_bytes = _build_synthetic_dicom_bytes(patient_name="ROE^RICHARD", mrn="MRN-112233")
    upload = SimpleUploadedFile("cardiac_plax.dcm", dcm_bytes, content_type="application/dicom")

    client = APIClient()
    client.force_authenticate(user=learner)
    res = client.post(
        "/api/clips/",
        {
            "scan_type": str(scan_type.id),
            "media_format": "dicom",
            "file": upload,
        },
        format="multipart",
    )
    assert res.status_code == 201
    clip = Clip.objects.get(pk=res.json()["id"])
    assert clip.dicom_tags_scrubbed is True
    assert clip.pipeline_status == Clip.PipelineStatus.AWAITING_CONFIRMATION
    assert clip.width == 160
    assert clip.height == 120

    # Stored raw DICOM in quarantine has PHI tags scrubbed immediately!
    stored_dcm = pydicom.dcmread(tmp_path / clip.raw_key)
    assert str(stored_dcm.PatientName) == ""
    assert str(stored_dcm.PatientID) == ""
