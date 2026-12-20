"""Minimal Locust load-test skeleton targeting `/api/v1/health/` through Nginx."""

from __future__ import annotations

from locust import HttpUser, between, task


class PulseSeatHealthLoadUser(HttpUser):
    """Baseline synthetic load user validating Nginx least_conn distribution across replicas."""

    wait_time = between(0.1, 0.5)

    @task
    def check_api_health(self) -> None:
        with self.client.get("/api/v1/health/", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Unexpected HTTP status {response.status_code}")
                return
            body = response.json()
            if body.get("status") != "ok":
                response.failure(f"Degraded health payload: {body!r}")
