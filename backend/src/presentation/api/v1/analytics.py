"""Organizer analytics endpoint (`/api/v1/organizer/events/{event_id}/analytics/`)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any
from uuid import UUID

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from src.composition.container import get_container
from src.domain.value_objects.role import UserRole
from src.presentation.api.v1.auth import require_authenticated_user
from src.presentation.api.v1.exceptions import ErrorEnvelopeSerializer


class EventAnalyticsResponseSerializer(serializers.Serializer[dict[str, Any]]):
    """Inventory breakdown, order totals, gross revenue, and conversion rate."""

    event_id = serializers.UUIDField(read_only=True)
    title = serializers.CharField(read_only=True)
    total_seats = serializers.IntegerField(read_only=True)
    available_seats = serializers.IntegerField(read_only=True)
    held_seats = serializers.IntegerField(read_only=True)
    confirmed_seats = serializers.IntegerField(read_only=True)
    refunded_seats = serializers.IntegerField(read_only=True)
    paid_orders_count = serializers.IntegerField(read_only=True)
    refunded_orders_count = serializers.IntegerField(read_only=True)
    gross_revenue_cents = serializers.IntegerField(read_only=True)
    currency = serializers.CharField(read_only=True)
    conversion_rate_percent = serializers.FloatField(read_only=True)


class OrganizerEventAnalyticsAPIView(APIView):
    """Expose revenue and seat inventory analytics to owning organizer or ADMIN."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="organizer_event_analytics_retrieve",
        summary="Get organizer analytics for an event (owning organizer or admin)",
        parameters=[OpenApiParameter("event_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        responses={
            status.HTTP_200_OK: EventAnalyticsResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
            status.HTTP_403_FORBIDDEN: ErrorEnvelopeSerializer,
            status.HTTP_404_NOT_FOUND: ErrorEnvelopeSerializer,
        },
        tags=["Organizer"],
    )
    def get(self, request: Request, event_id: UUID) -> Response:
        user = require_authenticated_user(request)
        analytics = get_container().get_organizer_analytics_use_case.execute(
            event_id=event_id,
            actor_user_id=user.id,
            actor_role=UserRole(user.role),
        )
        return Response(asdict(analytics), status=status.HTTP_200_OK)
