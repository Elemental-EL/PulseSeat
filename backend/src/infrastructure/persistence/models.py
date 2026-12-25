"""Django ORM persistence models for PulseSeat Sprints 1 & 2."""

from __future__ import annotations

import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base ORM model providing audit timestamps for concrete persistence tables."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UserRoleChoices(models.TextChoices):
    """Database-level choices mirroring domain UserRole."""

    CUSTOMER = "CUSTOMER", "Customer"
    ORGANIZER = "ORGANIZER", "Organizer"
    ADMIN = "ADMIN", "Admin"


class User(AbstractUser):
    """Custom PulseSeat user model carrying explicit RBAC role."""

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=16,
        choices=UserRoleChoices.choices,
        default=UserRoleChoices.CUSTOMER,
        db_index=True,
    )

    class Meta:
        db_table = "persistence_user"


class EventModel(TimeStampedModel):
    """Persistent representation of an Event aggregate."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    venue = models.CharField(max_length=200)
    starts_at = models.DateTimeField(db_index=True)
    sale_starts_at = models.DateTimeField(db_index=True)
    organizer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="organized_events",
    )
    status = models.CharField(max_length=16, default="PUBLISHED", db_index=True)

    class Meta:
        db_table = "persistence_event"
        ordering = ["starts_at", "id"]


class SeatModel(TimeStampedModel):
    """Persistent seat inventory with optimistic concurrency version tracking."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(
        EventModel,
        on_delete=models.CASCADE,
        related_name="seats",
    )
    section = models.CharField(max_length=16)
    row = models.CharField(max_length=16)
    number = models.PositiveIntegerField()
    price_cents = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="USD")
    status = models.CharField(max_length=16, default="AVAILABLE", db_index=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "persistence_seat"
        constraints = [
            models.UniqueConstraint(
                fields=["event", "section", "row", "number"],
                name="uq_seat_event_code",
            ),
        ]
        indexes = [
            models.Index(fields=["event", "status"], name="idx_seat_event_status"),
        ]


class ReservationModel(TimeStampedModel):
    """Persistent temporary seat reservation hold."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(
        EventModel,
        on_delete=models.CASCADE,
        related_name="reservations",
    )
    seat = models.ForeignKey(
        SeatModel,
        on_delete=models.CASCADE,
        related_name="reservations",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="reservations",
    )
    status = models.CharField(max_length=16, default="ACTIVE", db_index=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "persistence_reservation"
        indexes = [
            models.Index(fields=["seat", "status"], name="idx_res_seat_status"),
            models.Index(fields=["user", "-created_at"], name="idx_res_user_created"),
        ]


class OrderModel(TimeStampedModel):
    """Persistent ticket purchase order linked to reservation, seat, and idempotency key."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reservation = models.ForeignKey(
        ReservationModel,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    event = models.ForeignKey(
        EventModel,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    seat = models.ForeignKey(
        SeatModel,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    amount_cents = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="USD")
    provider = models.CharField(max_length=32)
    status = models.CharField(max_length=16, db_index=True)
    transaction_id = models.CharField(max_length=128, null=True, blank=True)
    ticket_code = models.CharField(max_length=128, null=True, blank=True, unique=True)
    idempotency_key = models.CharField(max_length=128, db_index=True)

    class Meta:
        db_table = "persistence_order"
        indexes = [
            models.Index(fields=["user", "-created_at"], name="idx_order_user_created"),
            models.Index(fields=["event", "status"], name="idx_order_event_status"),
        ]


class IdempotencyKeyModel(models.Model):
    """Relational idempotency key registry scoped per user."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="idempotency_keys",
    )
    key = models.CharField(max_length=128)
    request_fingerprint = models.CharField(max_length=64)
    order = models.ForeignKey(
        OrderModel,
        on_delete=models.CASCADE,
        related_name="idempotency_records",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "persistence_idempotency_key"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "key"],
                name="uq_idempotency_user_key",
            ),
        ]


class AuditLogModel(models.Model):
    """Append-only structured audit trail model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_type = models.CharField(max_length=64, db_index=True)
    aggregate_id = models.UUIDField(db_index=True)
    actor_user_id = models.IntegerField(null=True, blank=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "persistence_audit_log"
