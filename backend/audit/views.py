"""Director-only searchable AuditEvent read-only ViewSet."""

from __future__ import annotations

from django.db.models import QuerySet
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import IsProgramDirector

from .models import AuditEvent
from .serializers import AuditEventSerializer


class AuditEventViewSet(viewsets.ReadOnlyModelViewSet[AuditEvent]):
    serializer_class = AuditEventSerializer
    permission_classes = [IsAuthenticated, IsProgramDirector]
    filterset_fields = ("action", "target_type", "actor")
    search_fields = ("target_id", "action", "actor__username", "actor__email")
    ordering_fields = ("created_at",)

    def get_queryset(self) -> QuerySet[AuditEvent]:
        return AuditEvent.objects.select_related("actor").order_by("-created_at")
