"""Flash-sale contention Locust scenario exercising auth, seat map, holds, and checkout."""

from __future__ import annotations

import random
from uuid import uuid4

from locust import HttpUser, between, task

_PAYMENT_PROVIDERS: tuple[str, ...] = ("modern_card", "wallet", "legacy_bank")


class PulseSeatFlashSaleUser(HttpUser):
    """Simulates concurrent fans competing for seats and completing idempotent checkouts."""

    wait_time = between(0.1, 0.5)

    def on_start(self) -> None:
        suffix = uuid4().hex[:10]
        self._headers: dict[str, str] = {}
        self._event_ids: list[str] = []

        reg_response = self.client.post(
            "/api/v1/auth/register/",
            json={
                "username": f"fan_{suffix}",
                "email": f"fan_{suffix}@loadtest.local",
                "password": "LoadTestPassword!2026",
                "role": "CUSTOMER",
            },
            name="/api/v1/auth/register/",
        )
        if reg_response.status_code == 201:
            access_token = str(reg_response.json()["access"])
            self._headers = {"Authorization": f"Bearer {access_token}"}

        events_response = self.client.get("/api/v1/events/", name="/api/v1/events/")
        if events_response.status_code == 200:
            results = events_response.json().get("results", [])
            self._event_ids = [str(item["id"]) for item in results]

    @task(3)
    def browse_and_reserve_flash_sale(self) -> None:
        if not self._headers or not self._event_ids:
            return

        event_id = random.choice(self._event_ids)
        seat_map_res = self.client.get(
            f"/api/v1/events/{event_id}/seats/",
            name="/api/v1/events/[event_id]/seats/",
        )
        if seat_map_res.status_code != 200:
            return

        available_seats = [
            seat
            for seat in seat_map_res.json().get("seats", [])
            if seat.get("status") == "AVAILABLE"
        ]
        if not available_seats:
            return

        target_seat_id = str(random.choice(available_seats)["id"])
        reservation_id: str | None = None

        with self.client.post(
            f"/api/v1/events/{event_id}/reservations/",
            json={"seat_id": target_seat_id},
            headers=self._headers,
            name="/api/v1/events/[event_id]/reservations/",
            catch_response=True,
        ) as res:
            if res.status_code == 201:
                reservation_id = str(res.json()["id"])
                res.success()
            elif res.status_code in {409, 429}:
                # Expected high-contention / anti-scalping outcomes during flash sales.
                res.success()
            else:
                res.failure(f"Unexpected reservation status {res.status_code}: {res.text}")
                return

        if reservation_id is not None:
            provider = random.choice(_PAYMENT_PROVIDERS)
            checkout_headers = {
                **self._headers,
                "Idempotency-Key": str(uuid4()),
            }
            with self.client.post(
                "/api/v1/checkout/",
                json={"reservation_id": reservation_id, "payment_provider": provider},
                headers=checkout_headers,
                name="/api/v1/checkout/",
                catch_response=True,
            ) as checkout_res:
                if checkout_res.status_code in {200, 201, 402, 409}:
                    checkout_res.success()
                else:
                    checkout_res.failure(
                        f"Unexpected checkout status {checkout_res.status_code}: "
                        f"{checkout_res.text}"
                    )

    @task(1)
    def check_api_health(self) -> None:
        with self.client.get("/api/v1/health/", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Unexpected HTTP status {response.status_code}")
                return
            body = response.json()
            if body.get("status") != "ok":
                response.failure(f"Degraded health payload: {body!r}")
