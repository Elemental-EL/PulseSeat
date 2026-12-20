"""API v1 URL routing table."""

from __future__ import annotations

from django.urls import URLPattern, path

from src.presentation.api.v1.health import HealthCheckAPIView

app_name = "api-v1"

urlpatterns: list[URLPattern] = [
    path("health/", HealthCheckAPIView.as_view(), name="health-check"),
]
