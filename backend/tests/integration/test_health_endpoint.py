"""Integration smoke tests for `/api/v1/health/` and `/health/` load-balancer probes."""

from __future__ import annotations

import socket
from datetime import datetime

import pytest
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.parametrize("endpoint", ["/api/v1/health/", "/health/"])
def test_health_endpoint_returns_service_status_and_instance_hostname(
    api_client: APIClient,
    endpoint: str,
) -> None:
    """Verify health probe returns 200 OK with expected service metadata and container hostname."""
    response = api_client.get(endpoint)

    assert response.status_code == status.HTTP_200_OK
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "pulseseat-api"
    assert payload["instance"] == socket.gethostname()

    parsed_timestamp = datetime.fromisoformat(payload["timestamp"])
    assert parsed_timestamp.tzinfo is not None


def test_health_endpoint_rejects_mutating_http_methods(api_client: APIClient) -> None:
    """Verify non-GET methods are rejected with 405 Method Not Allowed."""
    response = api_client.post("/api/v1/health/", data={}, format="json")
    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
