"""Centralized DRF exception handler translating DomainError hierarchy to HTTP envelopes."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers, status
from rest_framework.exceptions import APIException, AuthenticationFailed, NotAuthenticated
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from src.domain.exceptions import (
    DomainError,
    EntityNotFoundError,
    IdempotencyConflictError,
    InvalidOrderTransitionError,
    InvalidSeatTransitionError,
    PaymentFailedError,
    PermissionDeniedError,
    ReservationExpiredError,
    ReservationLimitExceededError,
    SeatAlreadyLockedError,
    SeatUnavailableError,
    ValidationError,
)
from src.infrastructure.observability.metrics import (
    CHECKOUT_REQUESTS_TOTAL,
    RESERVATIONS_TOTAL,
)

_DOMAIN_STATUS_MAP: dict[type[DomainError], int] = {
    ValidationError: status.HTTP_400_BAD_REQUEST,
    PaymentFailedError: status.HTTP_402_PAYMENT_REQUIRED,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
    EntityNotFoundError: status.HTTP_404_NOT_FOUND,
    InvalidSeatTransitionError: status.HTTP_409_CONFLICT,
    InvalidOrderTransitionError: status.HTTP_409_CONFLICT,
    IdempotencyConflictError: status.HTTP_409_CONFLICT,
    SeatAlreadyLockedError: status.HTTP_409_CONFLICT,
    SeatUnavailableError: status.HTTP_409_CONFLICT,
    ReservationExpiredError: status.HTTP_409_CONFLICT,
    ReservationLimitExceededError: status.HTTP_429_TOO_MANY_REQUESTS,
}


class ErrorDetailSerializer(serializers.Serializer[dict[str, Any]]):
    """Schema serializer for structured error details."""

    code = serializers.CharField(read_only=True)
    message = serializers.CharField(read_only=True)


class ErrorEnvelopeSerializer(serializers.Serializer[dict[str, Any]]):
    """Schema serializer for the uniform API error envelope."""

    error = ErrorDetailSerializer(read_only=True)


def _extract_error_message(data: Any) -> str:
    if isinstance(data, dict):
        if "detail" in data:
            return str(data["detail"])
        parts: list[str] = []
        for field_name, val in data.items():
            if isinstance(val, list):
                joined = "; ".join(str(item) for item in val)
                parts.append(f"{field_name}: {joined}")
            else:
                parts.append(f"{field_name}: {val}")
        return " | ".join(parts) if parts else "Request failed."
    if isinstance(data, list):
        return "; ".join(str(item) for item in data)
    return str(data)


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Map DomainError subclasses and DRF APIExceptions into uniform JSON error envelopes."""
    if isinstance(exc, DomainError):
        if isinstance(exc, ReservationLimitExceededError):
            RESERVATIONS_TOTAL.labels(outcome="limit_exceeded").inc()
        elif isinstance(
            exc, SeatAlreadyLockedError | SeatUnavailableError | InvalidSeatTransitionError
        ):
            RESERVATIONS_TOTAL.labels(outcome="conflict").inc()
        elif isinstance(exc, IdempotencyConflictError):
            CHECKOUT_REQUESTS_TOTAL.labels(provider="unknown", outcome="conflict").inc()

        http_status = _DOMAIN_STATUS_MAP.get(type(exc), status.HTTP_400_BAD_REQUEST)
        return Response(
            {"error": {"code": exc.code, "message": exc.message}},
            status=http_status,
        )

    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    error_code = "API_ERROR"
    if isinstance(exc, APIException):
        default_code = getattr(exc, "default_code", "api_error")
        error_code = str(default_code).upper()

    # DRF downgrades 401 -> 403 when a view clears authentication_classes (e.g. login/refresh).
    if isinstance(exc, AuthenticationFailed | NotAuthenticated):
        response.status_code = status.HTTP_401_UNAUTHORIZED

    response.data = {
        "error": {
            "code": error_code,
            "message": _extract_error_message(response.data),
        }
    }
    return response
