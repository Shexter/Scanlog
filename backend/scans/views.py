"""Object-isolated Clip API ViewSet."""

from __future__ import annotations

from django.db.models import QuerySet
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from accounts.models import User
from accounts.permissions import ClipObjectPermission

from .models import Clip
from .serializers import ClipSerializer
from .services import visible_clips_for


class ClipViewSet(viewsets.ReadOnlyModelViewSet[Clip]):
    serializer_class = ClipSerializer
    permission_classes = [IsAuthenticated, ClipObjectPermission]

    def get_queryset(self) -> QuerySet[Clip]:
        user = self.request.user
        if not isinstance(user, User):
            return Clip.objects.none()
        return visible_clips_for(user)
