"""Explicit Composition Root package."""

from __future__ import annotations

from src.composition.container import (
    ApplicationContainer,
    build_container,
    get_container,
    reset_in_memory_locks,
)

__all__ = [
    "ApplicationContainer",
    "build_container",
    "get_container",
    "reset_in_memory_locks",
]
