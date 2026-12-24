"""Django admin registrations for PulseSeat persistence models."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from src.infrastructure.persistence.models import (
    AuditLogModel,
    EventModel,
    ReservationModel,
    SeatModel,
    User,
)

if TYPE_CHECKING:
    _UserModelAdmin = UserAdmin[User]
    _EventModelAdmin = admin.ModelAdmin[EventModel]
    _SeatModelAdmin = admin.ModelAdmin[SeatModel]
    _ReservationModelAdmin = admin.ModelAdmin[ReservationModel]
    _AuditLogModelAdmin = admin.ModelAdmin[AuditLogModel]
else:
    _UserModelAdmin = UserAdmin
    _EventModelAdmin = admin.ModelAdmin
    _SeatModelAdmin = admin.ModelAdmin
    _ReservationModelAdmin = admin.ModelAdmin
    _AuditLogModelAdmin = admin.ModelAdmin


@admin.register(User)
class PulseSeatUserAdmin(_UserModelAdmin):
    list_display = ("username", "email", "role", "is_staff", "is_active")
    list_filter = ("role", "is_staff", "is_active")


@admin.register(EventModel)
class EventAdmin(_EventModelAdmin):
    list_display = ("title", "venue", "status", "starts_at", "organizer")
    list_filter = ("status",)
    search_fields = ("title", "venue")


@admin.register(SeatModel)
class SeatAdmin(_SeatModelAdmin):
    list_display = ("event", "section", "row", "number", "status", "price_cents", "version")
    list_filter = ("status", "section")


@admin.register(ReservationModel)
class ReservationAdmin(_ReservationModelAdmin):
    list_display = ("id", "event", "seat", "user", "status", "expires_at")
    list_filter = ("status",)


@admin.register(AuditLogModel)
class AuditLogAdmin(_AuditLogModelAdmin):
    list_display = ("event_type", "aggregate_id", "actor_user_id", "created_at")
    list_filter = ("event_type",)
