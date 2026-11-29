"""Private object storage & signed expiring URL service (ADR-0004, ADR-0006).

Uses `boto3` S3v4 presigned URLs against MinIO/S3 when `settings.USE_S3` is True,
and HMAC `TimestampSigner` expiring URLs against `MEDIA_ROOT` when False.
"""

from __future__ import annotations

import mimetypes
import shutil
from pathlib import Path
from typing import IO, Any
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.http import FileResponse, HttpRequest, HttpResponse
from django.http.response import HttpResponseBase
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny

_SIGNER_SALT = "scanlog-media-read-v1"


def _s3_client(*, endpoint_url: str | None = None) -> Any:
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url or settings.AWS_S3_ENDPOINT_URL,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_S3_REGION_NAME,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _local_path(key: str) -> Path:
    root = Path(settings.MEDIA_ROOT).resolve()
    target = (root / key.lstrip("/")).resolve()
    if root not in target.parents and target != root:
        raise ValueError("Invalid storage key path traversal.")
    return target


def put_object_bytes(
    key: str, data: bytes, *, content_type: str = "application/octet-stream"
) -> None:
    if settings.USE_S3:
        _s3_client().put_object(
            Bucket=settings.AWS_STORAGE_BUCKET_NAME,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        return
    dest = _local_path(key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def put_object_fileobj(
    key: str, fileobj: IO[bytes], *, content_type: str = "application/octet-stream"
) -> None:
    """Stream a file-like object into storage without buffering it whole in memory."""
    if settings.USE_S3:
        _s3_client().upload_fileobj(
            fileobj,
            settings.AWS_STORAGE_BUCKET_NAME,
            key,
            ExtraArgs={"ContentType": content_type},
        )
        return
    dest = _local_path(key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as out:
        shutil.copyfileobj(fileobj, out)


def upload_from_path(
    key: str, src: Path, *, content_type: str = "application/octet-stream"
) -> None:
    with src.open("rb") as fh:
        put_object_fileobj(key, fh, content_type=content_type)


def download_to_path(key: str, dest: Path) -> None:
    """Stream `key` to a local file (S3 multipart download / local copy)."""
    if settings.USE_S3:
        _s3_client().download_file(settings.AWS_STORAGE_BUCKET_NAME, key, str(dest))
        return
    shutil.copyfile(_local_path(key), dest)


def get_object_bytes(key: str) -> bytes:
    if settings.USE_S3:
        resp = _s3_client().get_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=key)
        return bytes(resp["Body"].read())
    return _local_path(key).read_bytes()


def object_exists(key: str) -> bool:
    if not key:
        return False
    if settings.USE_S3:
        try:
            _s3_client().head_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=key)
            return True
        except ClientError:
            return False
    return _local_path(key).is_file()


def delete_object(key: str) -> None:
    if not key:
        return
    if settings.USE_S3:
        _s3_client().delete_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=key)
        return
    path = _local_path(key)
    if path.exists():
        path.unlink()


def generate_signed_read_url(key: str, *, ttl_seconds: int | None = None) -> str:
    """Generate a short-lived signed GET URL for `key`."""
    ttl = ttl_seconds if ttl_seconds is not None else int(settings.PRESIGNED_URL_TTL_SECONDS)
    if settings.USE_S3:
        # Sign against AWS_S3_PUBLIC_ENDPOINT_URL so Host header matches browser fetch.
        public_client = _s3_client(endpoint_url=settings.AWS_S3_PUBLIC_ENDPOINT_URL)
        return str(
            public_client.generate_presigned_url(
                ClientMethod="get_object",
                Params={"Bucket": settings.AWS_STORAGE_BUCKET_NAME, "Key": key},
                ExpiresIn=ttl,
            )
        )
    signer = TimestampSigner(salt=_SIGNER_SALT)
    signed_token = signer.sign(key)
    return f"/api/media/signed/?token={quote(signed_token, safe='')}"


@extend_schema(exclude=True)
@api_view(["GET"])
@permission_classes([AllowAny])
def signed_local_media_view(request: HttpRequest) -> HttpResponseBase:
    """Serve local media ONLY when accompanied by an unexpired HMAC signature."""
    token = request.GET.get("token", "")
    if not token:
        return HttpResponse("Missing signature.", status=403)
    signer = TimestampSigner(salt=_SIGNER_SALT)
    try:
        key = signer.unsign(token, max_age=int(settings.PRESIGNED_URL_TTL_SECONDS))
        path = _local_path(key)
    except (SignatureExpired, BadSignature, ValueError):
        return HttpResponse("Invalid or expired media signature.", status=403)

    if not path.is_file():
        return HttpResponse("Media object not found.", status=404)
    content_type, _ = mimetypes.guess_type(path.name)
    return FileResponse(path.open("rb"), content_type=content_type or "application/octet-stream")
