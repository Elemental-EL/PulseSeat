"""API v1 URL routing table."""

from __future__ import annotations

from django.urls import URLPattern, path

from src.presentation.api.v1.analytics import OrganizerEventAnalyticsAPIView
from src.presentation.api.v1.auth import (
    CurrentUserAPIView,
    LoginAPIView,
    RefreshTokenAPIView,
    RegisterAPIView,
)
from src.presentation.api.v1.events import (
    EventDetailAPIView,
    EventListCreateAPIView,
    EventSeatMapAPIView,
)
from src.presentation.api.v1.health import HealthCheckAPIView
from src.presentation.api.v1.orders import (
    CheckoutAPIView,
    MyOrdersAPIView,
    OrderDetailAPIView,
    OrderRefundAPIView,
)
from src.presentation.api.v1.reservations import (
    EventReservationCreateAPIView,
    MyReservationsAPIView,
    ReservationCancelAPIView,
)

app_name = "api-v1"

urlpatterns: list[URLPattern] = [
    path("health/", HealthCheckAPIView.as_view(), name="health-check"),
    # Auth
    path("auth/register/", RegisterAPIView.as_view(), name="auth-register"),
    path("auth/login/", LoginAPIView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshTokenAPIView.as_view(), name="auth-refresh"),
    path("auth/me/", CurrentUserAPIView.as_view(), name="auth-me"),
    # Events & Seat Map
    path("events/", EventListCreateAPIView.as_view(), name="events-list-create"),
    path("events/<uuid:event_id>/", EventDetailAPIView.as_view(), name="events-detail"),
    path("events/<uuid:event_id>/seats/", EventSeatMapAPIView.as_view(), name="events-seats"),
    # Reservations
    path(
        "events/<uuid:event_id>/reservations/",
        EventReservationCreateAPIView.as_view(),
        name="events-reservations-create",
    ),
    path("reservations/me/", MyReservationsAPIView.as_view(), name="reservations-me"),
    path(
        "reservations/<uuid:reservation_id>/",
        ReservationCancelAPIView.as_view(),
        name="reservations-cancel",
    ),
    # Checkout & Orders
    path("checkout/", CheckoutAPIView.as_view(), name="checkout-create"),
    path("orders/me/", MyOrdersAPIView.as_view(), name="orders-me"),
    path("orders/<uuid:order_id>/", OrderDetailAPIView.as_view(), name="orders-detail"),
    path("orders/<uuid:order_id>/refund/", OrderRefundAPIView.as_view(), name="orders-refund"),
    # Organizer Analytics
    path(
        "organizer/events/<uuid:event_id>/analytics/",
        OrganizerEventAnalyticsAPIView.as_view(),
        name="organizer-event-analytics",
    ),
]
