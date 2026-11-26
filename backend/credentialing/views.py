"""ScanType ViewSet and Credentialing Progress endpoints."""

from __future__ import annotations

from django.core.cache import cache
from django.db.models import QuerySet
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import IsProgramDirector
from audit.models import AuditEvent
from audit.services import record_audit_event

from .models import ScanType
from .pdf import render_learner_logbook_pdf
from .serializers import CredentialingProgressItemSerializer, ScanTypeSerializer
from .services import (
    SCAN_TYPES_LIST_CACHE_KEY,
    compute_learner_progress,
    upsert_scan_type_config,
)


class ScanTypeViewSet(viewsets.ModelViewSet[ScanType]):
    serializer_class = ScanTypeSerializer

    def get_permissions(self) -> list[BasePermission]:
        if self.request.method in SAFE_METHODS:
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsProgramDirector()]

    def get_queryset(self) -> QuerySet[ScanType]:
        return (
            ScanType.objects.select_related("rubric", "threshold")
            .prefetch_related("rubric__criteria")
            .order_by("name")
        )

    def list(self, request: Request, *args: object, **kwargs: object) -> Response:
        if not request.query_params:
            cached_payload = cache.get(SCAN_TYPES_LIST_CACHE_KEY)
            if cached_payload is not None:
                return Response(cached_payload)
        response = super().list(request, *args, **kwargs)
        if not request.query_params and response.status_code == status.HTTP_200_OK:
            cache.set(SCAN_TYPES_LIST_CACHE_KEY, response.data, timeout=300)
        return response

    def perform_destroy(self, instance: ScanType) -> None:
        super().perform_destroy(instance)
        cache.delete(SCAN_TYPES_LIST_CACHE_KEY)

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        assert isinstance(request.user, User)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        st = upsert_scan_type_config(
            actor=request.user,
            scan_type=None,
            validated_data=dict(serializer.validated_data),
            request=request._request,
        )
        refreshed = self.get_queryset().get(pk=st.pk)
        return Response(self.get_serializer(refreshed).data, status=status.HTTP_201_CREATED)

    def update(self, request: Request, *args: object, **kwargs: object) -> Response:
        assert isinstance(request.user, User)
        partial = bool(kwargs.get("partial", False))
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        st = upsert_scan_type_config(
            actor=request.user,
            scan_type=instance,
            validated_data=dict(serializer.validated_data),
            request=request._request,
        )
        refreshed = self.get_queryset().get(pk=st.pk)
        return Response(self.get_serializer(refreshed).data)


@extend_schema(
    summary=(
        "Return per-ScanType credentialing progress for current Learner "
        "(or `?learner=<uuid>` for Director)"
    ),
    responses={200: CredentialingProgressItemSerializer(many=True)},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def credentialing_progress_view(request: Request) -> Response:
    assert isinstance(request.user, User)
    target_learner = request.user

    learner_param = request.query_params.get("learner")
    if learner_param and str(request.user.id) != learner_param:
        if not request.user.has_role_group(User.Role.PROGRAM_DIRECTOR):
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)
        target_learner = get_object_or_404(User, pk=learner_param)

    progress = compute_learner_progress(target_learner)
    return Response(progress)


@extend_schema(
    summary="Export downloadable PDF POCUS training logbook",
    responses={(200, "application/pdf"): OpenApiTypes.BINARY},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def credentialing_logbook_pdf_view(request: Request) -> HttpResponse:
    assert isinstance(request.user, User)
    target_learner = request.user

    learner_param = request.query_params.get("learner")
    if learner_param and str(request.user.id) != learner_param:
        if not request.user.has_role_group(User.Role.PROGRAM_DIRECTOR):
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)
        target_learner = get_object_or_404(User, pk=learner_param)

    pdf_bytes = render_learner_logbook_pdf(target_learner)
    record_audit_event(
        actor=request.user,
        action=AuditEvent.Action.LOGBOOK_EXPORTED,
        target_type="logbook",
        target_id=str(target_learner.id),
        metadata={"learner_username": target_learner.username, "bytes": len(pdf_bytes)},
        request=request._request,
    )
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="scanlog-logbook-{target_learner.username}.pdf"'
    )
    return response
