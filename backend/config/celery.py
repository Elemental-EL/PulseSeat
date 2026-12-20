"""Celery application entrypoint."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from celery import Celery

backend_dir = Path(__file__).resolve().parents[1]
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

app = Celery("pulseseat")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
