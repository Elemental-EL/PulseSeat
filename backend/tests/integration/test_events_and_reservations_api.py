"""End-to-end integration tests for events, seat maps, reservations, and idempotent seeding."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APIClient

from src.composition.container import reset_in_memory_locks
from src.infrastructure.persistence.models import EventModel, SeatModel


def _register_and_get_token(client: APIClient, *, username: str, email: str, role: str) -> str:
    response = client.post(
        "/api/v1/auth/register/",
        data={
            "username": username,
            "email": email,
            "password": "StrongPassword!2026",
            "role": role,
        },
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    return str(response.json()["access"])


@pytest.mark.django_db
def test_event_creation_seat_map_and_reservation_lifecycle(api_client: APIClient) -> None:
    reset_in_memory_locks()

    organizer_token = _register_and_get_token(
        api_client,
        username="org_elena",
        email="elena@example.com",
        role="ORGANIZER",
    )
    customer1_token = _register_and_get_token(
        api_client,
        username="cust_one",
        email="cust1@example.com",
        role="CUSTOMER",
    )
    customer2_token = _register_and_get_token(
        api_client,
        username="cust_two",
        email="cust2@example.com",
        role="CUSTOMER",
    )

    now = datetime.now(UTC)
    event_payload = {
        "title": "Flash Rock Night",
        "description": "High-concurrency arena show",
        "venue": "Pulse Arena",
        "starts_at": (now + timedelta(days=7)).isoformat(),
        "sale_starts_at": (now - timedelta(minutes=5)).isoformat(),
        "tiers": [
            {
                "section": "VIP",
                "rows": ["A"],
                "seats_per_row": 2,
                "price_cents": 20000,
                "currency": "USD",
            },
            {
                "section": "STD",
                "rows": ["B"],
                "seats_per_row": 2,
                "price_cents": 8000,
                "currency": "USD",
            },
        ],
    }

    # Customer cannot create an event -> 403 Forbidden.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {customer1_token}")
    forbidden_res = api_client.post("/api/v1/events/", data=event_payload, format="json")
    assert forbidden_res.status_code == status.HTTP_403_FORBIDDEN
    assert forbidden_res.json()["error"]["code"] == "PERMISSION_DENIED"

    # Organizer creates event + 4 seats -> 201 Created.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {organizer_token}")
    created_res = api_client.post("/api/v1/events/", data=event_payload, format="json")
    assert created_res.status_code == status.HTTP_201_CREATED
    event_id = created_res.json()["id"]
    assert created_res.json()["total_seats"] == 4
    assert created_res.json()["available_seats"] == 4

    # Public lists events and fetches sorted seat map.
    api_client.credentials()
    list_res = api_client.get("/api/v1/events/")
    assert list_res.status_code == status.HTTP_200_OK
    assert list_res.json()["count"] == 1

    detail_res = api_client.get(f"/api/v1/events/{event_id}/")
    assert detail_res.status_code == status.HTTP_200_OK
    assert detail_res.json()["title"] == "Flash Rock Night"

    seat_map_res = api_client.get(f"/api/v1/events/{event_id}/seats/")
    assert seat_map_res.status_code == status.HTTP_200_OK
    seats = seat_map_res.json()["seats"]
    assert [s["code"] for s in seats] == ["STD-B-1", "STD-B-2", "VIP-A-1", "VIP-A-2"]
    target_seat_id = seats[0]["id"]

    # Customer 1 reserves seat -> 201 Created.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {customer1_token}")
    hold_res = api_client.post(
        f"/api/v1/events/{event_id}/reservations/",
        data={"seat_id": target_seat_id},
        format="json",
    )
    assert hold_res.status_code == status.HTTP_201_CREATED
    reservation_id = hold_res.json()["id"]
    assert hold_res.json()["status"] == "ACTIVE"

    my_res = api_client.get("/api/v1/reservations/me/")
    assert my_res.status_code == status.HTTP_200_OK
    assert len(my_res.json()) == 1
    assert my_res.json()[0]["id"] == reservation_id

    # Customer 2 tries reserving the same seat -> 409 Conflict.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {customer2_token}")
    conflict_res = api_client.post(
        f"/api/v1/events/{event_id}/reservations/",
        data={"seat_id": target_seat_id},
        format="json",
    )
    assert conflict_res.status_code == status.HTTP_409_CONFLICT
    assert conflict_res.json()["error"]["code"] == "INVALID_SEAT_TRANSITION"

    # Customer 2 cannot cancel Customer 1's reservation -> 403 Forbidden.
    cancel_forbidden = api_client.delete(f"/api/v1/reservations/{reservation_id}/")
    assert cancel_forbidden.status_code == status.HTTP_403_FORBIDDEN

    # Customer 1 cancels reservation -> 200 OK, seat returns to AVAILABLE.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {customer1_token}")
    cancel_ok = api_client.delete(f"/api/v1/reservations/{reservation_id}/")
    assert cancel_ok.status_code == status.HTTP_200_OK
    assert cancel_ok.json()["status"] == "CANCELLED"

    # Customer 2 can now reserve the freed seat -> 201 Created.
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {customer2_token}")
    rehold_res = api_client.post(
        f"/api/v1/events/{event_id}/reservations/",
        data={"seat_id": target_seat_id},
        format="json",
    )
    assert rehold_res.status_code == status.HTTP_201_CREATED
    assert rehold_res.json()["status"] == "ACTIVE"


@pytest.mark.django_db
def test_seed_demo_data_command_is_idempotent() -> None:
    call_command("seed_demo_data")
    event_count_first = EventModel.objects.count()
    seat_count_first = SeatModel.objects.count()
    assert event_count_first == 3
    assert seat_count_first == 142

    call_command("seed_demo_data")
    assert EventModel.objects.count() == event_count_first
    assert SeatModel.objects.count() == seat_count_first
