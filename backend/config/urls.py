"""Root URL configuration mounting API v1, OpenAPI 3.1 docs, health, and Prometheus metrics."""

from __future__ import annotations

from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from src.presentation.api.v1.health import HealthCheckAPIView

urlpatterns: list[URLPattern | URLResolver] = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("src.presentation.api.v1.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("health/", HealthCheckAPIView.as_view(), name="root-health-check"),
    path("", include("django_prometheus.urls")),
]
