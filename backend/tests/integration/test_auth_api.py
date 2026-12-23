"""Integration tests for JWT auth endpoints (`/api/v1/auth/`)."""

from __future__ import annotations

import pytest
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_register_login_refresh_and_me_flow(api_client: APIClient) -> None:
    reg_response = api_client.post(
        "/api/v1/auth/register/",
        data={
            "username": "alice_fan",
            "email": "alice@example.com",
            "password": "StrongPassword!2026",
            "role": "CUSTOMER",
        },
        format="json",
    )
    assert reg_response.status_code == status.HTTP_201_CREATED
    reg_payload = reg_response.json()
    assert reg_payload["user"]["role"] == "CUSTOMER"
    assert reg_payload["access"]
    assert reg_payload["refresh"]

    # Reject public ADMIN self-registration.
    admin_reg = api_client.post(
        "/api/v1/auth/register/",
        data={
            "username": "mallory",
            "email": "mallory@example.com",
            "password": "StrongPassword!2026",
            "role": "ADMIN",
        },
        format="json",
    )
    assert admin_reg.status_code == status.HTTP_400_BAD_REQUEST
    assert "error" in admin_reg.json()

    # Reject invalid login credentials with 401.
    bad_login = api_client.post(
        "/api/v1/auth/login/",
        data={"username": "alice_fan", "password": "wrong-password"},
        format="json",
    )
    assert bad_login.status_code == status.HTTP_401_UNAUTHORIZED
    assert "error" in bad_login.json()

    # Valid login returns JWT tokens + role.
    login_response = api_client.post(
        "/api/v1/auth/login/",
        data={"username": "alice_fan", "password": "StrongPassword!2026"},
        format="json",
    )
    assert login_response.status_code == status.HTTP_200_OK
    login_payload = login_response.json()
    assert login_payload["user"]["role"] == "CUSTOMER"

    # Refresh token returns new access token; bogus token returns 401.
    refresh_ok = api_client.post(
        "/api/v1/auth/refresh/",
        data={"refresh": login_payload["refresh"]},
        format="json",
    )
    assert refresh_ok.status_code == status.HTTP_200_OK
    assert refresh_ok.json()["access"]

    refresh_bad = api_client.post(
        "/api/v1/auth/refresh/",
        data={"refresh": "not-a-valid-jwt"},
        format="json",
    )
    assert refresh_bad.status_code == status.HTTP_401_UNAUTHORIZED

    # /me/ requires auth.
    unauth_me = api_client.get("/api/v1/auth/me/")
    assert unauth_me.status_code == status.HTTP_401_UNAUTHORIZED

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh_ok.json()['access']}")
    auth_me = api_client.get("/api/v1/auth/me/")
    assert auth_me.status_code == status.HTTP_200_OK
    assert auth_me.json()["username"] == "alice_fan"
    assert auth_me.json()["role"] == "CUSTOMER"
