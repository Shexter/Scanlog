"""Clip ViewSet and workflow actions (redactions, confirmation, review, feedback, reassign)."""

from __future__ import annotations

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle

from accounts.models import User
from accounts.permissions import (
    ClipObjectPermission,
    IsLearner,
    IsProgramDirector,
    IsReviewerOrDirector,
)
from accounts.throttles import UploadRateThrottle
from reviews.models import FeedbackNote
from reviews.serializers import (
    FeedbackNoteSerializer,
    ReviewSubmissionSerializer,
    ReviewSummarySerializer,
)
from reviews.services import create_feedback_note, submit_clip_review

from .models import Clip
from .serializers import (
    ClipSerializer,
    ClipStreamUrlsSerializer,
    ReassignClipSerializer,
    RedactionBoxUpdateSerializer,
)
from .services import (
    build_clip_stream_urls,
    confirm_clip_redaction,
    create_clip_submission,
    reassign_clip_reviewer,
    replace_redaction_boxes,
    visible_clips_for,
)


class ClipViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet[Clip],
):
    serializer_class = ClipSerializer
    permission_classes = [IsAuthenticated, ClipObjectPermission]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = (
        "scan_type",
        "scan_type__code",
        "redaction_status",
        "pipeline_status",
        "assigned_reviewer",
    )
    search_fields = ("original_filename", "learner__username", "scan_type__name")
    ordering_fields = ("created_at", "updated_at")

    def get_permissions(self) -> list[BasePermission]:
        if self.action == "create":
            return [IsAuthenticated(), IsLearner()]
        return list(super().get_permissions())  # type: ignore[arg-type]

    def get_throttles(self) -> list[BaseThrottle]:
        if self.action == "create":
            return [UploadRateThrottle()]
        return list(super().get_throttles())

    def get_queryset(self) -> QuerySet[Clip]:
        user = self.request.user
        if not isinstance(user, User):
            return Clip.objects.none()
        return visible_clips_for(user)

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        assert isinstance(request.user, User)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        clip = create_clip_submission(
            learner=request.user,
            validated_data=dict(serializer.validated_data),
            request=request._request,
        )
        refreshed = self.get_queryset().get(pk=clip.pk)
        return Response(self.get_serializer(refreshed).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: ClipStreamUrlsSerializer})
    @action(
        detail=True,
        methods=["get"],
        url_path="stream",
        permission_classes=[IsAuthenticated, ClipObjectPermission],
    )
    def stream(self, request: Request, pk: str | None = None) -> Response:
        assert isinstance(request.user, User)
        clip = self.get_object()
        payload = build_clip_stream_urls(
            clip=clip,
            viewer=request.user,
            request=request._request,
        )
        return Response(payload)

    @extend_schema(request=RedactionBoxUpdateSerializer, responses={200: ClipSerializer})
    @action(
        detail=True,
        methods=["put"],
        url_path="redactions",
        permission_classes=[IsAuthenticated, IsReviewerOrDirector, ClipObjectPermission],
    )
    def redactions(self, request: Request, pk: str | None = None) -> Response:
        assert isinstance(request.user, User)
        clip = self.get_object()
        serializer = RedactionBoxUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        replace_redaction_boxes(
            clip=clip,
            actor=request.user,
            boxes_data=list(serializer.validated_data["boxes"]),
            request=request._request,
        )
        refreshed = self.get_queryset().get(pk=clip.pk)
        return Response(ClipSerializer(refreshed).data)

    @extend_schema(request=None, responses={200: ClipSerializer})
    @action(
        detail=True,
        methods=["post"],
        url_path="confirm-redaction",
        permission_classes=[IsAuthenticated, IsReviewerOrDirector, ClipObjectPermission],
    )
    def confirm_redaction(self, request: Request, pk: str | None = None) -> Response:
        assert isinstance(request.user, User)
        clip = self.get_object()
        confirm_clip_redaction(clip=clip, actor=request.user, request=request._request)
        refreshed = self.get_queryset().get(pk=clip.pk)
        return Response(ClipSerializer(refreshed).data)

    @extend_schema(request=ReassignClipSerializer, responses={200: ClipSerializer})
    @action(
        detail=True,
        methods=["post"],
        url_path="reassign",
        permission_classes=[IsAuthenticated, IsProgramDirector, ClipObjectPermission],
    )
    def reassign(self, request: Request, pk: str | None = None) -> Response:
        assert isinstance(request.user, User)
        clip = self.get_object()
        serializer = ReassignClipSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_reviewer = get_object_or_404(User, pk=serializer.validated_data["reviewer_id"])
        reassign_clip_reviewer(
            clip=clip,
            director=request.user,
            new_reviewer=new_reviewer,
            request=request._request,
        )
        refreshed = self.get_queryset().get(pk=clip.pk)
        return Response(ClipSerializer(refreshed).data)

    @extend_schema(request=ReviewSubmissionSerializer, responses={200: ReviewSummarySerializer})
    @action(
        detail=True,
        methods=["post"],
        url_path="review",
        permission_classes=[IsAuthenticated, IsReviewerOrDirector, ClipObjectPermission],
    )
    def submit_review(self, request: Request, pk: str | None = None) -> Response:
        assert isinstance(request.user, User)
        clip = self.get_object()
        serializer = ReviewSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = submit_clip_review(
            clip=clip,
            reviewer=request.user,
            scores=dict(serializer.validated_data["scores"]),
            overall_comment=str(serializer.validated_data.get("overall_comment", "")),
            request=request._request,
        )
        return Response(ReviewSummarySerializer(review).data, status=status.HTTP_200_OK)

    @extend_schema(
        request=FeedbackNoteSerializer,
        responses={200: FeedbackNoteSerializer(many=True), 201: FeedbackNoteSerializer},
    )
    @action(
        detail=True,
        methods=["get", "post"],
        url_path="feedback-notes",
        permission_classes=[IsAuthenticated, ClipObjectPermission],
    )
    def feedback_notes(self, request: Request, pk: str | None = None) -> Response:
        assert isinstance(request.user, User)
        clip = self.get_object()

        if request.method == "GET":
            roots = (
                FeedbackNote.objects.filter(clip=clip, parent__isnull=True)
                .select_related("author")
                .prefetch_related("replies__author")
                .order_by("timestamp_ms", "created_at")
            )
            return Response(FeedbackNoteSerializer(roots, many=True).data)

        serializer = FeedbackNoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        note = create_feedback_note(
            clip=clip,
            author=request.user,
            timestamp_ms=int(serializer.validated_data.get("timestamp_ms", 0)),
            body=str(serializer.validated_data["body"]),
            parent=serializer.validated_data.get("parent"),
        )
        return Response(FeedbackNoteSerializer(note).data, status=status.HTTP_201_CREATED)
