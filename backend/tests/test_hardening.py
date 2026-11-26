"""Milestone M10 security hardening, magic-byte validation, headers, and caching tests."""

from __future__ import annotations

from typing import Any

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from accounts.models import User
from scans.models import Clip
from tests.factories import ScanTypeFactory, UserFactory


@pytest.mark.django_db
def test_login_rate_throttle_returns_429_when_budget_exceeded(settings: Any) -> None:
    cache.clear()
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {"login": "2/min", "upload": "10/hour"},
    }
    UserFactory(username="throttle_user", password="right-password")
    client = APIClient()

    for _ in range(2):
        r = client.post(
            "/api/auth/login/",
            {"username": "throttle_user", "password": "wrong-password"},
            format="json",
        )
        assert r.status_code == 401

    throttled = client.post(
        "/api/auth/login/",
        {"username": "throttle_user", "password": "wrong-password"},
        format="json",
    )
    assert throttled.status_code == 429
    cache.clear()


@pytest.mark.django_db
def test_upload_rate_throttle_returns_429_when_budget_exceeded(settings: Any) -> None:
    cache.clear()
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {"login": "10/min", "upload": "1/hour"},
    }
    learner = UserFactory(role=User.Role.LEARNER)
    st = ScanTypeFactory(code="fast", name="FAST")
    client = APIClient()
    client.force_authenticate(user=learner)

    first = client.post(
        "/api/clips/", {"scan_type": str(st.id), "media_format": "mp4"}, format="json"
    )
    assert first.status_code == 201

    second = client.post(
        "/api/clips/", {"scan_type": str(st.id), "media_format": "mp4"}, format="json"
    )
    assert second.status_code == 429
    cache.clear()


@pytest.mark.django_db
def test_upload_rejects_spoofed_magic_bytes_and_oversized_files(settings: Any) -> None:
    cache.clear()
    learner = UserFactory(role=User.Role.LEARNER)
    st = ScanTypeFactory(code="lung", name="Lung")
    client = APIClient()
    client.force_authenticate(user=learner)

    # 1. Shell script disguised as .mp4 rejected with 400
    spoof_mp4 = SimpleUploadedFile("evil.mp4", b"#!/bin/sh\necho pwned\n", content_type="video/mp4")
    r1 = client.post(
        "/api/clips/",
        {"scan_type": str(st.id), "media_format": "mp4", "file": spoof_mp4},
        format="multipart",
    )
    assert r1.status_code == 400
    assert Clip.objects.count() == 0

    # 2. Random bytes disguised as .dcm (missing DICM at offset 128) rejected with 400
    spoof_dcm = SimpleUploadedFile("evil.dcm", b"\x00" * 200, content_type="application/dicom")
    r2 = client.post(
        "/api/clips/",
        {"scan_type": str(st.id), "media_format": "dicom", "file": spoof_dcm},
        format="multipart",
    )
    assert r2.status_code == 400
    assert Clip.objects.count() == 0

    # 3. Valid ISO-BMFF header exceeding MAX_UPLOAD_BYTES rejected with 400
    settings.MAX_UPLOAD_BYTES = 64
    big_mp4 = SimpleUploadedFile(
        "huge.mp4",
        b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 128,
        content_type="video/mp4",
    )
    r3 = client.post(
        "/api/clips/",
        {"scan_type": str(st.id), "media_format": "mp4", "file": big_mp4},
        format="multipart",
    )
    assert r3.status_code == 400
    assert Clip.objects.count() == 0


def test_security_headers_present_on_api_responses(client: Any) -> None:
    res = client.get("/api/health/")
    assert res.status_code == 200
    assert "Content-Security-Policy" in res.headers
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "Permissions-Policy" in res.headers


@pytest.mark.django_db
def test_scan_types_list_is_cached_and_invalidated_on_director_update(
    django_assert_max_num_queries: Any,
) -> None:
    cache.clear()
    director = UserFactory(role=User.Role.PROGRAM_DIRECTOR)
    st = ScanTypeFactory(code="ocular", name="Ocular")
    client = APIClient()
    client.force_authenticate(user=director)

    # First call populates cache
    first = client.get("/api/scan-types/")
    assert first.status_code == 200
    assert first.json()["results"][0]["name"] == "Ocular"

    # Second call hits cache -> 0 ScanType queries!
    with django_assert_max_num_queries(0):
        cached_res = client.get("/api/scan-types/")
    assert cached_res.json()["results"][0]["name"] == "Ocular"

    # Director update invalidates cache immediately
    upd = client.patch(f"/api/scan-types/{st.id}/", {"name": "Ocular POCUS"}, format="json")
    assert upd.status_code == 200
    after = client.get("/api/scan-types/")
    assert after.json()["results"][0]["name"] == "Ocular POCUS"
    cache.clear()
