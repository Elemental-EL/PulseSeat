"""Pytest shared fixtures and cross-platform path bootstrap."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from rest_framework.test import APIClient

BACKEND_ROOT: Path = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")


@pytest.fixture
def api_client() -> APIClient:
    """Return an unauthenticated DRF APIClient instance."""
    return APIClient()
