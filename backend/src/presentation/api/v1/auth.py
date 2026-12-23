"""JWT authentication and user profile endpoints (`/api/v1/auth/`)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from src.infrastructure.persistence.models import User, UserRoleChoices
from src.presentation.api.v1.exceptions import ErrorEnvelopeSerializer

PUBLIC_REGISTRATION_ROLES: tuple[tuple[str, str], ...] = (
    (UserRoleChoices.CUSTOMER, "Customer"),
    (UserRoleChoices.ORGANIZER, "Organizer"),
)


def require_authenticated_user(request: Request) -> User:
    """Narrow DRF request.user to our custom User model or raise 401 NotAuthenticated."""
    user = request.user
    if not isinstance(user, User) or not user.is_authenticated:
        raise NotAuthenticated("Authentication credentials were not provided.")
    return user


def _issue_tokens(user: User) -> tuple[str, str]:
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    access = refresh.access_token
    access["role"] = user.role
    return str(access), str(refresh)


def _serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
    }


class UserProfileSerializer(serializers.Serializer[dict[str, Any]]):
    """Public profile fields for an authenticated PulseSeat user."""

    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    role = serializers.ChoiceField(choices=UserRoleChoices.choices, read_only=True)


class RegisterRequestSerializer(serializers.Serializer[dict[str, Any]]):
    """Inbound payload for public account registration (CUSTOMER or ORGANIZER only)."""

    username = serializers.CharField(min_length=3, max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)
    role = serializers.ChoiceField(
        choices=PUBLIC_REGISTRATION_ROLES,
        default=UserRoleChoices.CUSTOMER,
        required=False,
    )

    def validate_username(self, value: str) -> str:
        normalized = value.strip()
        if User.objects.filter(username__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return normalized

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class LoginRequestSerializer(serializers.Serializer[dict[str, Any]]):
    """Inbound credentials for JWT login."""

    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, max_length=128)


class AuthTokensResponseSerializer(serializers.Serializer[dict[str, Any]]):
    """JWT access/refresh pair paired with the authenticated user profile."""

    user = UserProfileSerializer(read_only=True)
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)


class TokenRefreshRequestSerializer(serializers.Serializer[dict[str, Any]]):
    """Inbound refresh token payload."""

    refresh = serializers.CharField()


class TokenRefreshResponseSerializer(serializers.Serializer[dict[str, Any]]):
    """Newly issued short-lived JWT access token."""

    access = serializers.CharField(read_only=True)


class RegisterAPIView(APIView):
    """Register a CUSTOMER or ORGANIZER user and return JWT tokens."""

    authentication_classes: Sequence[type[BaseAuthentication]] = ()
    permission_classes: Sequence[type[BasePermission]] = (AllowAny,)

    @extend_schema(
        operation_id="auth_register",
        summary="Register a new PulseSeat account",
        request=RegisterRequestSerializer,
        responses={
            status.HTTP_201_CREATED: AuthTokensResponseSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorEnvelopeSerializer,
        },
        tags=["Auth"],
    )
    def post(self, request: Request) -> Response:
        serializer = RegisterRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        user = User.objects.create_user(
            username=validated["username"],
            email=validated["email"],
            password=validated["password"],
            role=validated.get("role", UserRoleChoices.CUSTOMER),
        )
        access, refresh = _issue_tokens(user)
        return Response(
            {
                "user": _serialize_user(user),
                "access": access,
                "refresh": refresh,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginAPIView(APIView):
    """Authenticate username/password and return JWT access + refresh tokens."""

    authentication_classes: Sequence[type[BaseAuthentication]] = ()
    permission_classes: Sequence[type[BasePermission]] = (AllowAny,)

    @extend_schema(
        operation_id="auth_login",
        summary="Obtain JWT access and refresh tokens",
        request=LoginRequestSerializer,
        responses={
            status.HTTP_200_OK: AuthTokensResponseSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorEnvelopeSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
        },
        tags=["Auth"],
    )
    def post(self, request: Request) -> Response:
        serializer = LoginRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        user = authenticate(
            request=request,
            username=validated["username"],
            password=validated["password"],
        )
        if not isinstance(user, User) or not user.is_active:
            raise AuthenticationFailed("Invalid username or password.")

        access, refresh = _issue_tokens(user)
        return Response(
            {
                "user": _serialize_user(user),
                "access": access,
                "refresh": refresh,
            },
            status=status.HTTP_200_OK,
        )


class RefreshTokenAPIView(APIView):
    """Exchange a valid refresh token for a fresh access token."""

    authentication_classes: Sequence[type[BaseAuthentication]] = ()
    permission_classes: Sequence[type[BasePermission]] = (AllowAny,)

    @extend_schema(
        operation_id="auth_refresh",
        summary="Refresh JWT access token",
        request=TokenRefreshRequestSerializer,
        responses={
            status.HTTP_200_OK: TokenRefreshResponseSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorEnvelopeSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
        },
        tags=["Auth"],
    )
    def post(self, request: Request) -> Response:
        serializer = TokenRefreshRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_refresh = str(serializer.validated_data["refresh"])

        try:
            refresh_token = RefreshToken(raw_refresh)  # type: ignore[arg-type]
        except TokenError as exc:
            raise AuthenticationFailed("Invalid or expired refresh token.") from exc

        return Response(
            {"access": str(refresh_token.access_token)},
            status=status.HTTP_200_OK,
        )


class CurrentUserAPIView(APIView):
    """Return the authenticated user's profile."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="auth_me",
        summary="Get current authenticated user profile",
        responses={
            status.HTTP_200_OK: UserProfileSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
        },
        tags=["Auth"],
    )
    def get(self, request: Request) -> Response:
        user = require_authenticated_user(request)
        return Response(_serialize_user(user), status=status.HTTP_200_OK)
