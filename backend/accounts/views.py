"""Session + CSRF authentication views (`/api/auth/*`, ADR-0002)."""

from __future__ import annotations

from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from audit.models import AuditEvent
from audit.services import record_audit_event

from .models import User
from .serializers import LoginSerializer, UserMeSerializer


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


@extend_schema(summary="Destroy active session", responses={204: None})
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
