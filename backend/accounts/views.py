"""Session + CSRF authentication views and Director cohort/user management ViewSets."""

from __future__ import annotations

from django.contrib.auth import authenticate, login, logout
from django.db.models import QuerySet
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from audit.models import AuditEvent
from audit.services import record_audit_event

from .models import Cohort, User
from .permissions import IsProgramDirector
from .serializers import CohortSerializer, LoginSerializer, UserMeSerializer
from .throttles import LoginRateThrottle


@extend_schema(
    summary="Issue CSRF cookie and token",
    responses={
        200: inline_serializer(
            name="CsrfTokenResponse",
            fields={"csrfToken": serializers.CharField()},
        )
    },
)
@ensure_csrf_cookie
@api_view(["GET"])
@permission_classes([AllowAny])
def csrf_token_view(request: Request) -> Response:
    return Response({"csrfToken": get_token(request._request)})


@extend_schema(
    summary="Authenticate via session cookie + CSRF",
    request=LoginSerializer,
    responses={200: UserMeSerializer},
)
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginRateThrottle])
def login_view(request: Request) -> Response:
    # LEARN: DRF's APIView marks views csrf_exempt so SessionAuthentication can run
    # enforce_csrf, which it skips when anonymous! Explicitly calling enforce_csrf
    # here closes Login-CSRF before credentials are checked.
    SessionAuthentication().enforce_csrf(request)

    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = authenticate(
        request._request,
        username=serializer.validated_data["username"],
        password=serializer.validated_data["password"],
    )
    if not isinstance(user, User) or not user.is_active:
        return Response(
            {"detail": "Invalid credentials."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    login(request._request, user)
    record_audit_event(
        actor=user,
        action=AuditEvent.Action.USER_AUTHENTICATED,
        target_type="user",
        target_id=str(user.id),
        request=request._request,
    )
    return Response(UserMeSerializer(user).data, status=status.HTTP_200_OK)


@extend_schema(summary="Destroy active session", request=None, responses={204: None})
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request: Request) -> Response:
    logout(request._request)
    return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(
    summary="Return current authenticated user profile", responses={200: UserMeSerializer}
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request: Request) -> Response:
    assert isinstance(request.user, User)
    return Response(UserMeSerializer(request.user).data)


class UserViewSet(viewsets.ReadOnlyModelViewSet[User]):
    """Program Director directory of active users filterable by role."""

    serializer_class = UserMeSerializer
    permission_classes = [IsAuthenticated, IsProgramDirector]
    filterset_fields = ("role", "is_active")
    search_fields = ("username", "email", "first_name", "last_name")

    def get_queryset(self) -> QuerySet[User]:
        return User.objects.prefetch_related("groups").order_by("username")


class CohortViewSet(viewsets.ModelViewSet[Cohort]):
    """Program Director CRUD for training Cohorts and learner/reviewer membership."""

    serializer_class = CohortSerializer
    permission_classes = [IsAuthenticated, IsProgramDirector]

    def get_queryset(self) -> QuerySet[Cohort]:
        return Cohort.objects.select_related("program_director").prefetch_related(
            "learners", "reviewers"
        )
