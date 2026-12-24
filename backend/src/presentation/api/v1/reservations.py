"""Seat reservation creation, listing, and cancellation endpoints."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any
from uuid import UUID

from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from src.application.dtos.reservation import (
    CancelReservationInputDTO,
    ReserveSeatInputDTO,
)
from src.composition.container import get_container
from src.domain.entities.reservation import ReservationStatus
from src.domain.value_objects.role import UserRole
from src.presentation.api.v1.auth import require_authenticated_user
from src.presentation.api.v1.exceptions import ErrorEnvelopeSerializer

RESERVATION_STATUS_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (s.value, s.value) for s in ReservationStatus
)


class CreateReservationRequestSerializer(serializers.Serializer[dict[str, Any]]):
    """Inbound payload identifying the seat to hold."""

    seat_id = serializers.UUIDField()


class ReservationResponseSerializer(serializers.Serializer[dict[str, Any]]):
    """Serialized seat reservation hold."""

    id = serializers.UUIDField(read_only=True)
    event_id = serializers.UUIDField(read_only=True)
    seat_id = serializers.UUIDField(read_only=True)
    user_id = serializers.IntegerField(read_only=True)
    status = serializers.ChoiceField(choices=RESERVATION_STATUS_CHOICES, read_only=True)
    expires_at = serializers.DateTimeField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)


class EventReservationCreateAPIView(APIView):
    """Reserve (temporarily hold) an available seat under distributed locking."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="events_reservations_create",
        summary="Place a concurrency-safe temporary hold on a seat",
        parameters=[OpenApiParameter("event_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        request=CreateReservationRequestSerializer,
        responses={
            status.HTTP_201_CREATED: ReservationResponseSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorEnvelopeSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
            status.HTTP_404_NOT_FOUND: ErrorEnvelopeSerializer,
            status.HTTP_409_CONFLICT: ErrorEnvelopeSerializer,
        },
        tags=["Reservations"],
    )
    def post(self, request: Request, event_id: UUID) -> Response:
        user = require_authenticated_user(request)
        serializer = CreateReservationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        hold_ttl = int(getattr(settings, "SEAT_HOLD_TTL_SECONDS", 600))
        command = ReserveSeatInputDTO(
            event_id=event_id,
            seat_id=serializer.validated_data["seat_id"],
            user_id=user.id,
            hold_ttl_seconds=hold_ttl,
        )
        container = get_container()
        reservation = container.reserve_seat_use_case.execute(command)
        return Response(asdict(reservation), status=status.HTTP_201_CREATED)


class MyReservationsAPIView(APIView):
    """List all reservations owned by the authenticated user."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="reservations_me_list",
        summary="List authenticated user's seat reservations",
        responses={
            status.HTTP_200_OK: ReservationResponseSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
        },
        tags=["Reservations"],
    )
    def get(self, request: Request) -> Response:
        user = require_authenticated_user(request)
        container = get_container()
        items = container.list_user_reservations_use_case.execute(user_id=user.id)
        return Response([asdict(item) for item in items], status=status.HTTP_200_OK)


class ReservationCancelAPIView(APIView):
    """Cancel an active reservation owned by the caller (or admin) and release the seat."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="reservations_cancel",
        summary="Cancel an active seat reservation and release the seat",
        parameters=[OpenApiParameter("reservation_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        responses={
            status.HTTP_200_OK: ReservationResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
            status.HTTP_403_FORBIDDEN: ErrorEnvelopeSerializer,
            status.HTTP_404_NOT_FOUND: ErrorEnvelopeSerializer,
            status.HTTP_409_CONFLICT: ErrorEnvelopeSerializer,
        },
        tags=["Reservations"],
    )
    def delete(self, request: Request, reservation_id: UUID) -> Response:
        user = require_authenticated_user(request)
        command = CancelReservationInputDTO(
            reservation_id=reservation_id,
            actor_user_id=user.id,
            actor_role=UserRole(user.role),
        )
        container = get_container()
        updated = container.cancel_reservation_use_case.execute(command)
        return Response(asdict(updated), status=status.HTTP_200_OK)
