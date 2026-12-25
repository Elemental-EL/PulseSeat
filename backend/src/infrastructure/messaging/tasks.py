"""Celery asynchronous tasks for ticket/refund notifications and hold expiration."""

from __future__ import annotations

from typing import Any

import structlog
from celery import shared_task

logger = structlog.get_logger("pulseseat.celery")


@shared_task(  # type: ignore[untyped-decorator]
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def send_ticket_confirmation_task(
    self: Any,
    *,
    order_id: str,
    user_id: int,
    ticket_code: str,
    event_title: str,
) -> dict[str, str]:
    """Simulate asynchronous confirmation email/QR ticket dispatch with exponential backoff."""
    logger.info(
        "ticket_confirmation_dispatched",
        order_id=order_id,
        user_id=user_id,
        ticket_code=ticket_code,
        event_title=event_title,
    )
    return {"status": "sent", "order_id": order_id, "ticket_code": ticket_code}


@shared_task(  # type: ignore[untyped-decorator]
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def send_refund_confirmation_task(
    self: Any,
    *,
    order_id: str,
    user_id: int,
) -> dict[str, str]:
    """Simulate asynchronous refund confirmation email dispatch."""
    logger.info(
        "refund_confirmation_dispatched",
        order_id=order_id,
        user_id=user_id,
    )
    return {"status": "sent", "order_id": order_id}


@shared_task  # type: ignore[untyped-decorator]
def expire_stale_reservations_task() -> int:
    """Periodic Celery Beat task reclaiming overdue ACTIVE seat reservations."""
    # Lazy import avoids circular module initialization during Celery autodiscovery.
    from src.composition.container import get_container

    reclaimed = get_container().expire_stale_reservations_use_case.execute()
    logger.info("stale_reservations_reclaimed", count=reclaimed)
    return reclaimed
