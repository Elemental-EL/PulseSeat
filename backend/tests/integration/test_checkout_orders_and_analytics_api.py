"""Integration tests for checkout, idempotency, orders, refunds, analytics, and /metrics."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from src.infrastructure.persistence.models import AuditLogModel


def _register(client: APIClient, *, username: str, email: str, role: str) -> str:
    res = client.post(
        "/api/v1/auth/register/",
        data={
            "username": username,
            "email": email,
            "password": "StrongPassword!2026",
            "role": role,
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    return str(res.json()["access"])


@pytest.mark.django_db
def test_full_checkout_idempotency_refund_analytics_and_metrics_flow(
    api_client: APIClient,
) -> None:
    org_token = _register(
        api_client, username="org_s2", email="orgs2@example.com", role="ORGANIZER"
    )
    c1_token = _register(api_client, username="cust1_s2", email="c1s2@example.com", role="CUSTOMER")
    c2_token = _register(api_client, username="cust2_s2", email="c2s2@example.com", role="CUSTOMER")

    now = datetime.now(UTC)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {org_token}")
    event_res = api_client.post(
        "/api/v1/events/",
        data={
            "title": "Sprint 2 Launch Gala",
            "description": "End-to-end payment and analytics test event",
            "venue": "Pulse Dome",
            "starts_at": (now + timedelta(days=14)).isoformat(),
            "sale_starts_at": (now - timedelta(minutes=10)).isoformat(),
            "tiers": [
                {
                    "section": "VIP",
                    "rows": ["A"],
                    "seats_per_row": 6,
                    "price_cents": 15000,
                    "currency": "USD",
                }
            ],
        },
        format="json",
    )
    assert event_res.status_code == status.HTTP_201_CREATED
    # Verify security headers & X-Request-ID middleware.
    assert event_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert event_res.headers.get("X-Frame-Options") == "DENY"
    assert event_res.headers.get("X-Request-ID")

    event_id = event_res.json()["id"]
    seat_map_res = api_client.get(f"/api/v1/events/{event_id}/seats/")
    assert seat_map_res.status_code == status.HTTP_200_OK
    seat_ids = [s["id"] for s in seat_map_res.json()["seats"]]

    # Customer 1 reserves seat 0.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {c1_token}")
    hold_res = api_client.post(
        f"/api/v1/events/{event_id}/reservations/",
        data={"seat_id": seat_ids[0]},
        format="json",
    )
    assert hold_res.status_code == status.HTTP_201_CREATED
    reservation_id = hold_res.json()["id"]

    # Checkout succeeds -> 201 Created.
    checkout_res = api_client.post(
        "/api/v1/checkout/",
        data={"reservation_id": reservation_id, "payment_provider": "legacy_bank"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-key-1",
    )
    assert checkout_res.status_code == status.HTTP_201_CREATED
    order_payload = checkout_res.json()
    order_id = order_payload["id"]
    assert order_payload["status"] == "PAID"
    assert order_payload["provider"] == "legacy_bank"
    assert order_payload["ticket_code"].startswith("PS-")
    assert AuditLogModel.objects.filter(event_type="ORDER_PAID", aggregate_id=order_id).exists()

    # Exact idempotent replay -> 200 OK + X-Idempotent-Replay: true.
    replay_res = api_client.post(
        "/api/v1/checkout/",
        data={"reservation_id": reservation_id, "payment_provider": "legacy_bank"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-key-1",
    )
    assert replay_res.status_code == status.HTTP_200_OK
    assert replay_res.headers.get("X-Idempotent-Replay") == "true"
    assert replay_res.json()["id"] == order_id

    # Same key with different body -> 409 Conflict.
    conflict_res = api_client.post(
        "/api/v1/checkout/",
        data={"reservation_id": reservation_id, "payment_provider": "wallet"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-key-1",
    )
    assert conflict_res.status_code == status.HTTP_409_CONFLICT
    assert conflict_res.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    # Missing Idempotency-Key -> 400 Bad Request.
    missing_key_res = api_client.post(
        "/api/v1/checkout/",
        data={"reservation_id": reservation_id, "payment_provider": "modern_card"},
        format="json",
    )
    assert missing_key_res.status_code == status.HTTP_400_BAD_REQUEST

    # Owner can view orders/me and order detail.
    my_orders_res = api_client.get("/api/v1/orders/me/")
    assert my_orders_res.status_code == status.HTTP_200_OK
    assert len(my_orders_res.json()) == 1
    assert api_client.get(f"/api/v1/orders/{order_id}/").status_code == status.HTTP_200_OK

    # Customer 2 blocked by BOLA/IDOR guards on order detail and refund -> 403.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {c2_token}")
    assert api_client.get(f"/api/v1/orders/{order_id}/").status_code == status.HTTP_403_FORBIDDEN
    assert (
        api_client.post(f"/api/v1/orders/{order_id}/refund/").status_code
        == status.HTTP_403_FORBIDDEN
    )

    # Anti-scalping guard: Customer 2 holds 4 seats, 5th returns 429 Too Many Requests.
    for idx in range(1, 5):
        r = api_client.post(
            f"/api/v1/events/{event_id}/reservations/",
            data={"seat_id": seat_ids[idx]},
            format="json",
        )
        assert r.status_code == status.HTTP_201_CREATED
    limit_res = api_client.post(
        f"/api/v1/events/{event_id}/reservations/",
        data={"seat_id": seat_ids[5]},
        format="json",
    )
    assert limit_res.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert limit_res.json()["error"]["code"] == "RESERVATION_LIMIT_EXCEEDED"

    # Customer cannot view organizer analytics -> 403.
    assert (
        api_client.get(f"/api/v1/organizer/events/{event_id}/analytics/").status_code
        == status.HTTP_403_FORBIDDEN
    )

    # Organizer views accurate analytics.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {org_token}")
    analytics_before = api_client.get(f"/api/v1/organizer/events/{event_id}/analytics/")
    assert analytics_before.status_code == status.HTTP_200_OK
    stats = analytics_before.json()
    assert stats["total_seats"] == 6
    assert stats["confirmed_seats"] == 1
    assert stats["held_seats"] == 4
    assert stats["available_seats"] == 1
    assert stats["paid_orders_count"] == 1
    assert stats["gross_revenue_cents"] == 15000

    # Owner refunds order -> 200 OK, seat becomes REFUNDED, revenue resets to 0.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {c1_token}")
    refund_res = api_client.post(f"/api/v1/orders/{order_id}/refund/")
    assert refund_res.status_code == status.HTTP_200_OK
    assert refund_res.json()["status"] == "REFUNDED"

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {org_token}")
    analytics_after = api_client.get(f"/api/v1/organizer/events/{event_id}/analytics/")
    assert analytics_after.status_code == status.HTTP_200_OK
    assert analytics_after.json()["refunded_seats"] == 1
    assert analytics_after.json()["refunded_orders_count"] == 1
    assert analytics_after.json()["gross_revenue_cents"] == 0

    # Prometheus /metrics endpoint exposes custom Sprint 2 business metrics.
    api_client.credentials()
    metrics_res = api_client.get("/metrics")
    assert metrics_res.status_code == status.HTTP_200_OK
    metrics_text = metrics_res.content.decode("utf-8")
    for metric_name in (
        "pulseseat_checkout_requests_total",
        "pulseseat_reservations_total",
        "pulseseat_payment_duration_seconds",
        "pulseseat_seat_map_cache_total",
        "pulseseat_orders_refunded_total",
    ):
        assert metric_name in metrics_text
