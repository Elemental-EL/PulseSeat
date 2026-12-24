"""Idempotent management command seeding demo users, events, and seat maps."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import NAMESPACE_DNS, UUID, uuid5

from django.core.management.base import BaseCommand
from django.db import transaction

from src.infrastructure.persistence.models import EventModel, SeatModel, User, UserRoleChoices

_DEMO_EVENTS: tuple[dict[str, Any], ...] = (
    {
        "seed_key": "pulseseat.demo.event.aurora-symphony",
        "title": "Aurora Symphony World Tour",
        "description": "Live orchestral performance featuring immersive spatial audio staging.",
        "venue": "Grand Philharmonic Hall",
        "starts_offset_days": 30,
        "tiers": (
            ("VIP", ("A", "B"), 8, 18000, "USD"),
            ("STD", ("C", "D", "E", "F"), 8, 8500, "USD"),
        ),
    },
    {
        "seed_key": "pulseseat.demo.event.systems-summit",
        "title": "Global Systems Engineering Summit",
        "description": "Keynotes and workshops on distributed databases and high-concurrency APIs.",
        "venue": "Metro Convention Center",
        "starts_offset_days": 45,
        "tiers": (
            ("VIP", ("A", "B"), 5, 25000, "USD"),
            ("STD", ("C", "D", "E", "F"), 10, 12000, "USD"),
        ),
    },
    {
        "seed_key": "pulseseat.demo.event.midnight-theater",
        "title": "Midnight Grand Theater Premiere",
        "description": "Opening night gala screening and live cast Q&A.",
        "venue": "Imperial Lyric Theater",
        "starts_offset_days": 60,
        "tiers": (
            ("VIP", ("A", "B"), 6, 15000, "USD"),
            ("STD", ("C", "D", "E", "F"), 8, 7500, "USD"),
        ),
    },
)


def _deterministic_seat_id(event_seed_key: str, section: str, row: str, number: int) -> UUID:
    return uuid5(NAMESPACE_DNS, f"{event_seed_key}.{section}.{row}.{number}")


class Command(BaseCommand):
    """Idempotently seed demo organizer/customer accounts and 3 flash-sale events with seats."""

    help = "Idempotently seeds PulseSeat demo users, events, and seat inventories."

    def handle(self, *args: Any, **options: Any) -> None:
        now = datetime.now(UTC)
        created_seats_total = 0

        with transaction.atomic():
            organizer, org_created = User.objects.get_or_create(
                username="demo_organizer",
                defaults={
                    "email": "organizer@pulseseat.local",
                    "role": UserRoleChoices.ORGANIZER,
                    "first_name": "Elena",
                    "last_name": "Vance",
                },
            )
            if org_created:
                organizer.set_password("PulseSeatDemo!2026")
                organizer.save(update_fields=["password"])

            customer, cust_created = User.objects.get_or_create(
                username="demo_customer",
                defaults={
                    "email": "customer@pulseseat.local",
                    "role": UserRoleChoices.CUSTOMER,
                    "first_name": "Marcus",
                    "last_name": "Sterling",
                },
            )
            if cust_created:
                customer.set_password("PulseSeatDemo!2026")
                customer.save(update_fields=["password"])

            for spec in _DEMO_EVENTS:
                event_id = uuid5(NAMESPACE_DNS, spec["seed_key"])
                event, _ = EventModel.objects.get_or_create(
                    id=event_id,
                    defaults={
                        "title": spec["title"],
                        "description": spec["description"],
                        "venue": spec["venue"],
                        "starts_at": now + timedelta(days=int(spec["starts_offset_days"])),
                        "sale_starts_at": now - timedelta(hours=1),
                        "organizer": organizer,
                        "status": "PUBLISHED",
                    },
                )

                existing_codes = set(
                    SeatModel.objects.filter(event=event).values_list("section", "row", "number")
                )
                to_create: list[SeatModel] = []
                for section, rows, seats_per_row, price_cents, currency in spec["tiers"]:
                    for row_label in rows:
                        for num in range(1, seats_per_row + 1):
                            if (section, row_label, num) in existing_codes:
                                continue
                            to_create.append(
                                SeatModel(
                                    id=_deterministic_seat_id(
                                        spec["seed_key"], section, row_label, num
                                    ),
                                    event=event,
                                    section=section,
                                    row=row_label,
                                    number=num,
                                    price_cents=price_cents,
                                    currency=currency,
                                    status="AVAILABLE",
                                    version=1,
                                )
                            )

                if to_create:
                    SeatModel.objects.bulk_create(to_create, batch_size=500)
                    created_seats_total += len(to_create)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete (events={len(_DEMO_EVENTS)}, new_seats={created_seats_total}, "
                f"organizer_created={org_created}, customer_created={cust_created})."
            )
        )
