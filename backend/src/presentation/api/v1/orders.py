"""Checkout, ticket order query, and refund endpoints."""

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

from src.application.dtos.orders import CheckoutRequestDTO, RefundOrderInputDTO
from src.composition.container import get_container
from src.domain.entities.order import OrderStatus
from src.domain.exceptions import ValidationError
from src.domain.value_objects.payment import PaymentProvider
from src.domain.value_objects.role import UserRole
from src.infrastructure.observability.metrics import CHECKOUT_REQUESTS_TOTAL
from src.presentation.api.v1.auth import require_authenticated_user
from src.presentation.api.v1.exceptions import ErrorEnvelopeSerializer

PAYMENT_PROVIDER_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (p.value, p.value) for p in PaymentProvider
)
ORDER_STATUS_CHOICES: tuple[tuple[str, str], ...] = tuple((s.value, s.value) for s in OrderStatus)


class CheckoutRequestSerializer(serializers.Serializer[dict[str, Any]]):
    """Inbound payload for checking out an active seat reservation."""

    reservation_id = serializers.UUIDField()
    payment_provider = serializers.ChoiceField(choices=PAYMENT_PROVIDER_CHOICES)


class OrderResponseSerializer(serializers.Serializer[dict[str, Any]]):
    """Serialized ticket order and verifiable QR ticket code."""

    id = serializers.UUIDField(read_only=True)
    reservation_id = serializers.UUIDField(read_only=True)
    event_id = serializers.UUIDField(read_only=True)
    seat_id = serializers.UUIDField(read_only=True)
    user_id = serializers.IntegerField(read_only=True)
    amount_cents = serializers.IntegerField(read_only=True)
    currency = serializers.CharField(read_only=True)
    provider = serializers.ChoiceField(choices=PAYMENT_PROVIDER_CHOICES, read_only=True)
    status = serializers.ChoiceField(choices=ORDER_STATUS_CHOICES, read_only=True)
    transaction_id = serializers.CharField(allow_null=True, read_only=True)
    ticket_code = serializers.CharField(allow_null=True, read_only=True)
    idempotency_key = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class CheckoutAPIView(APIView):
    """Idempotent checkout converting an active seat hold into a paid order."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="checkout_create",
        summary="Check out an active seat reservation (requires Idempotency-Key header)",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.HEADER,
                required=True,
                description=(
                    "Unique client-generated key (1-128 chars) preventing duplicate charges."
                ),
            ),
        ],
        request=CheckoutRequestSerializer,
        responses={
            status.HTTP_201_CREATED: OrderResponseSerializer,
            status.HTTP_200_OK: OrderResponseSerializer,
            status.HTTP_400_BAD_REQUEST: ErrorEnvelopeSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
            status.HTTP_402_PAYMENT_REQUIRED: ErrorEnvelopeSerializer,
            status.HTTP_403_FORBIDDEN: ErrorEnvelopeSerializer,
            status.HTTP_404_NOT_FOUND: ErrorEnvelopeSerializer,
            status.HTTP_409_CONFLICT: ErrorEnvelopeSerializer,
        },
        tags=["Checkout & Orders"],
    )
    def post(self, request: Request) -> Response:
        user = require_authenticated_user(request)
        idempotency_key = request.headers.get("Idempotency-Key", "").strip()
        if not idempotency_key:
            raise ValidationError("Idempotency-Key header is required.")

        serializer = CheckoutRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        command = CheckoutRequestDTO(
            reservation_id=validated["reservation_id"],
            user_id=user.id,
            payment_provider=PaymentProvider(validated["payment_provider"]),
            idempotency_key=idempotency_key,
        )
        result = get_container().checkout_reservation_use_case.execute(command)
        payload = asdict(result.order)

        if result.idempotent_replay:
            CHECKOUT_REQUESTS_TOTAL.labels(
                provider=result.order.provider, outcome="idempotent_replay"
            ).inc()
            return Response(
                payload,
                status=status.HTTP_200_OK,
                headers={"X-Idempotent-Replay": "true"},
            )
        return Response(payload, status=status.HTTP_201_CREATED)


class MyOrdersAPIView(APIView):
    """List orders belonging to the authenticated user."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="orders_me_list",
        summary="List authenticated user's ticket orders",
        responses={
            status.HTTP_200_OK: OrderResponseSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
        },
        tags=["Checkout & Orders"],
    )
    def get(self, request: Request) -> Response:
        user = require_authenticated_user(request)
        orders = get_container().list_user_orders_use_case.execute(user_id=user.id)
        return Response([asdict(item) for item in orders], status=status.HTTP_200_OK)


class OrderDetailAPIView(APIView):
    """Retrieve a single order enforcing strict BOLA/IDOR ownership checks."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="orders_retrieve",
        summary="Get order and ticket details by ID (owner or admin)",
        parameters=[OpenApiParameter("order_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        responses={
            status.HTTP_200_OK: OrderResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
            status.HTTP_403_FORBIDDEN: ErrorEnvelopeSerializer,
            status.HTTP_404_NOT_FOUND: ErrorEnvelopeSerializer,
        },
        tags=["Checkout & Orders"],
    )
    def get(self, request: Request, order_id: UUID) -> Response:
        user = require_authenticated_user(request)
        order = get_container().get_order_detail_use_case.execute(
            order_id=order_id,
            actor_user_id=user.id,
            actor_role=UserRole(user.role),
        )
        return Response(asdict(order), status=status.HTTP_200_OK)


class OrderRefundAPIView(APIView):
    """Refund a PAID order owned by the caller (or admin)."""

    permission_classes: Sequence[type[BasePermission]] = (IsAuthenticated,)

    @extend_schema(
        operation_id="orders_refund",
        summary="Refund a paid ticket order (owner or admin)",
        parameters=[OpenApiParameter("order_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        request=None,
        responses={
            status.HTTP_200_OK: OrderResponseSerializer,
            status.HTTP_401_UNAUTHORIZED: ErrorEnvelopeSerializer,
            status.HTTP_402_PAYMENT_REQUIRED: ErrorEnvelopeSerializer,
            status.HTTP_403_FORBIDDEN: ErrorEnvelopeSerializer,
            status.HTTP_404_NOT_FOUND: ErrorEnvelopeSerializer,
            status.HTTP_409_CONFLICT: ErrorEnvelopeSerializer,
        },
        tags=["Checkout & Orders"],
    )
    def post(self, request: Request, order_id: UUID) -> Response:
        user = require_authenticated_user(request)
        refunded = get_container().refund_order_use_case.execute(
            RefundOrderInputDTO(
                order_id=order_id,
                actor_user_id=user.id,
                actor_role=UserRole(user.role),
            )
        )
        return Response(asdict(refunded), status=status.HTTP_200_OK)
