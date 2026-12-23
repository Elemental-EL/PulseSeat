"""Public event catalog, organizer event creation, and seat map endpoints (`/api/v1/events/`)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any, cast
from uuid import UUID

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from src.application.dtos.events import CreateEventInputDTO, SeatTierSpecDTO
from src.composition.container import get_container
from src.domain.entities.event import EventStatus
from src.domain.states.seat_state import SeatStatus
from src.domain.value_objects.role import UserRole
from src.presentation.api.v1.auth import require_authenticated_user
from src.presentation.api.v1.exceptions import ErrorEnvelopeSerializer

EVENT_STATUS_CHOICES: tuple[tuple[str, str], ...] = tuple((s.value, s.value) for s in EventStatus)
CREATABLE_EVENT_STATUS_CHOICES: tuple[tuple[str, str], ...] = (
    (EventStatus.PUBLISHED.value, EventStatus.PUBLISHED.value),
    (EventStatus.DRAFT.value, EventStatus.DRAFT.value),
)
SEAT_STATUS_CHOICES: tuple[tuple[str, str], ...] = tuple((s.value, s.value) for s in SeatStatus)


class EventPagination(PageNumberPagination):
    """Deterministic page-number pagination for published event listings."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class SeatTierSpecSerializer(serializers.Serializer[dict[str, Any]]):
    """Inbound pricing tier spec for generating venue seats."""

    section = serializers.CharField(max_length=16)
    rows = serializers.ListField(
        child=serializers.CharField(max_length=16),
        allow_empty=False,
    )
    seats_per_row = serializers.IntegerField(min_value=1, max_value=500)
    price_cents = serializers.IntegerField(min_value=0)
    currency = serializers.CharField(min_length=3, max_length=3, default="USD", required=False)


class CreateEventRequestSerializer(serializers.Serializer[dict[str, Any]]):
    """Inbound payload for creating an event with bulk seat inventory."""

    title = serializers.CharField(max_length=200)
    description = serializers.CharField(allow_blank=True, default="", required=False)
    venue = serializers.CharField(max_length=200)
    starts_at = serializers.DateTimeField()
    sale_starts_at = serializers.DateTimeField()
    tiers = SeatTierSpecSerializer(many=True, allow_empty=False)
    status = serializers.ChoiceField(
        choices=CREATABLE_EVENT_STATUS_CHOICES,
        default=EventStatus.PUBLISHED.value,
        required=False,
    )


class EventSummarySerializer(serializers.Serializer[dict[str, Any]]):
    """Event metadata paired with total and available seat counts."""

    id = serializers.UUIDField(read_only=True)
    title = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    venue = serializers.CharField(read_only=True)
    starts_at = serializers.DateTimeField(read_only=True)
    sale_starts_at = serializers.DateTimeField(read_only=True)
    organizer_id = serializers.IntegerField(read_only=True)
    status = serializers.ChoiceField(choices=EVENT_STATUS_CHOICES, read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    total_seats = serializers.IntegerField(read_only=True)
    available_seats = serializers.IntegerField(read_only=True)


class PaginatedEventListSerializer(serializers.Serializer[dict[str, Any]]):
    """Paginated response wrapper for event listings."""

    count = serializers.IntegerField(read_only=True)
    next = serializers.URLField(allow_null=True, read_only=True)
    previous = serializers.URLField(allow_null=True, read_only=True)
    results = EventSummarySerializer(many=True, read_only=True)


class SeatItemSerializer(serializers.Serializer[dict[str, Any]]):
    """Single seat entry within an event seat map."""

    id = serializers.UUIDField(read_only=True)
    code = serializers.CharField(read_only=True)
    section = serializers.CharField(read_only=True)
    row = serializers.CharField(read_only=True)
    number = serializers.IntegerField(read_only=True)
    price_cents = serializers.IntegerField(read_only=True)
    currency = serializers.CharField(read_only=True)
    status = serializers.ChoiceField(choices=SEAT_STATUS_CHOICES, read_only=True)


class EventSeatMapResponseSerializer(serializers.Serializer[dict[str, Any]]):
    """Event summary accompanied by its sorted seat inventory."""

    event = EventSummarySerializer(read_only=True)
    seats = SeatItemSerializer(many=True, read_only=True)


class EventListCreateAPIView(APIView):
    """List published events (public) or create a new event with seats (ORGANIZER/ADMIN)."""

    def get_permissions(self) -> list[BasePermission]:
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated()]

    @extend_schema(
        operation_id="events_list",
        summary="List published events with seat availability counts",
        parameters=[
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
        ],
        responses={status.HTTP_200_OK: PaginatedEventListSerializer},
        tags=["Events"],
    )
    def get(self, request: Request) -> Response:
        container = get_container()
        events = [asdict(item) for item in container.list_events_use_case.execute()]
        paginator = EventPagination()
        page = paginator.paginate_queryset(cast(Any, events), request, view=self)
        return paginator.get_paginated_response(page)

    @extend_schema(
        operation_id="events_create",
        summary="Create an event with bulk seat inventory (ORGANIZER/ADMIN only)",
        request=CreateEventRequestSerializer,
        responses={
            status.HTTP_201_CREATED: EventSummarySerializer,
            status.HTTP_400_BAD_REQUEST: ErrorEnvelopeSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
            status.HTTP_403_FORBIDDEN: ErrorEnvelopeSerializer,
        },
        tags=["Events"],
    )
    def post(self, request: Request) -> Response:
        user = require_authenticated_user(request)
        serializer = CreateEventRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        tiers = tuple(
            SeatTierSpecDTO(
                section=tier["section"],
                rows=tuple(tier["rows"]),
                seats_per_row=tier["seats_per_row"],
                price_cents=tier["price_cents"],
                currency=tier.get("currency", "USD"),
            )
            for tier in validated["tiers"]
        )
        command = CreateEventInputDTO(
            organizer_id=user.id,
            actor_role=UserRole(user.role),
            title=validated["title"],
            description=validated.get("description", ""),
            venue=validated["venue"],
            starts_at=validated["starts_at"],
            sale_starts_at=validated["sale_starts_at"],
            tiers=tiers,
            status=EventStatus(validated.get("status", EventStatus.PUBLISHED.value)),
        )
        container = get_container()
        created_event = container.create_event_use_case.execute(command)
        return Response(asdict(created_event), status=status.HTTP_201_CREATED)


class EventDetailAPIView(APIView):
    """Fetch public details and availability summary for a single event."""

    permission_classes: Sequence[type[BasePermission]] = (AllowAny,)

    @extend_schema(
        operation_id="events_retrieve",
        summary="Get event details and availability summary",
        parameters=[OpenApiParameter("event_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        responses={
            status.HTTP_200_OK: EventSummarySerializer,
            status.HTTP_404_NOT_FOUND: ErrorEnvelopeSerializer,
        },
        tags=["Events"],
    )
    def get(self, request: Request, event_id: UUID) -> Response:
        container = get_container()
        event_summary = container.get_event_detail_use_case.execute(event_id)
        return Response(asdict(event_summary), status=status.HTTP_200_OK)


class EventSeatMapAPIView(APIView):
    """Fetch public seat map for an event sorted by section, row, and number."""

    permission_classes: Sequence[type[BasePermission]] = (AllowAny,)

    @extend_schema(
        operation_id="events_seats_retrieve",
        summary="Get sorted seat map for an event",
        parameters=[OpenApiParameter("event_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        responses={
            status.HTTP_200_OK: EventSeatMapResponseSerializer,
            status.HTTP_404_NOT_FOUND: ErrorEnvelopeSerializer,
        },
        tags=["Events"],
    )
    def get(self, request: Request, event_id: UUID) -> Response:
        container = get_container()
        seat_map = container.get_event_seat_map_use_case.execute(event_id)
        return Response(
            {
                "event": asdict(seat_map.event),
                "seats": [asdict(seat) for seat in seat_map.seats],
            },
            status=status.HTTP_200_OK,
        )
