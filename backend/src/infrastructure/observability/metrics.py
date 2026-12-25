"""Custom Prometheus business metrics with strictly bounded low-cardinality labels.

Label Cardinality Policy:
- NEVER attach high-cardinality identifiers (`user_id`, `event_id`, `seat_id`, `order_id`).
- Allowed label values are finite enums/strings only.
"""

from __future__ import annotations

from prometheus_client import Counter, Histogram

RESERVATIONS_TOTAL = Counter(
    "pulseseat_reservations_total",
    "Total seat reservation lifecycle outcomes.",
    ["outcome"],
)

CHECKOUT_REQUESTS_TOTAL = Counter(
    "pulseseat_checkout_requests_total",
    "Total checkout outcomes by payment provider.",
    ["provider", "outcome"],
)

PAYMENT_REQUESTS_TOTAL = Counter(
    "pulseseat_payment_requests_total",
    "Total outbound payment gateway operations.",
    ["provider", "operation", "outcome"],
)

PAYMENT_DURATION_SECONDS = Histogram(
    "pulseseat_payment_duration_seconds",
    "Payment gateway call latency in seconds.",
    ["provider"],
)

SEAT_MAP_CACHE_TOTAL = Counter(
    "pulseseat_seat_map_cache_total",
    "Seat map caching proxy hits, misses, and invalidations.",
    ["result"],
)

ORDERS_REFUNDED_TOTAL = Counter(
    "pulseseat_orders_refunded_total",
    "Total refunded orders by payment provider.",
    ["provider"],
)
