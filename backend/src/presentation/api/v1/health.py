"""Load-balancer proof and container liveness endpoint (`GET /api/v1/health/`)."""

from __future__ import annotations

import socket
from collections.abc import Sequence
from datetime import UTC, datetime

from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckAPIView(APIView):
    """Stateless health probe returning container hostname to verify Nginx load balancing."""

    authentication_classes: Sequence[type[BaseAuthentication]] = ()
    permission_classes: Sequence[type[BasePermission]] = (AllowAny,)

    @extend_schema(
        summary="Service liveness & load-balancer replica probe",
        description=(
            "Returns service operational status and the serving container hostname "
            "to verify least-connections distribution across backend replicas."
        ),
        responses={
            status.HTTP_200_OK: inline_serializer(
                name="HealthCheckResponse",
                fields={
                    "status": serializers.CharField(),
                    "service": serializers.CharField(),
                    "instance": serializers.CharField(),
                    "timestamp": serializers.DateTimeField(),
                },
            )
        },
        tags=["System"],
    )
    def get(self, request: Request) -> Response:
        payload: dict[str, str] = {
            "status": "ok",
            "service": "pulseseat-api",
            "instance": socket.gethostname(),
            "timestamp": datetime.now(UTC).isoformat(),
        }
        return Response(payload, status=status.HTTP_200_OK)
