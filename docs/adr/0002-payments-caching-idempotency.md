# ADR 0002: Payment Patterns, Seat-Map Caching Proxy, Relational Idempotency & Low-Cardinality Metrics

- **Status:** Accepted
- **Date:** 2026-12-25
- **Deciders:** PulseSeat Architecture Team (`@elyar`, `@bahar`, `@maedeh`, `@andia`)

## Context

Sprint 2 introduces payment checkout across heterogeneous providers (modern card, internal wallet, and an incompatible legacy bank SDK), high-read flash-sale seat maps, safe retry semantics for payment requests, durable auditing, and production Prometheus telemetry—all without violating PulseSeat's strict Clean Architecture dependency rules.

## Decisions

### 1. GoF Strategy + Object Adapter + Factory + Decorator for Payments
- `src/domain/interfaces/payment_gateway.py` defines two pure-Python ports: `PaymentGateway` (`charge`, `refund`) and `PaymentGatewayResolver` (`resolve(provider)`).
- **Strategy:** `ModernCardGateway` and `WalletGateway` implement `PaymentGateway` directly.
- **Object Adapter:** `LegacyBankPaymentAdapter` translates `PaymentGateway` calls into the incompatible `LegacyBankSDK.make_tx` / `reverse_tx` interface without polluting domain or application logic with legacy status codes (`"00"`, `"51"`, `"12"`).
- **Decorator:** `InstrumentedPaymentGatewayDecorator` wraps every resolved gateway to emit Prometheus latency histograms, request counters, and `structlog` telemetry transparently.
- **Factory:** `PaymentGatewayFactory` implements `PaymentGatewayResolver`, wired exclusively in `src/composition/container.py`.
- **Trade-off:** Adds small wrapper indirection in exchange for zero coupling between use cases and third-party SDKs/observability libraries.

### 2. GoF Caching Proxy with Immediate Write-Through Invalidation
- `CachedSeatRepositoryProxy` wraps `DjangoSeatRepository` behind the `SeatRepository` interface and caches `list_by_event(event_id)` under `seatmap:v1:{event_id}` for 30 seconds.
- Any `save(seat)` or `bulk_create(seats)` delegates to PostgreSQL first and **immediately deletes** the event's cache key, ensuring seat maps stay accurate immediately after holds, confirmations, releases, and refunds.
- Redis failures are caught and logged so reads degrade gracefully to PostgreSQL instead of failing ticket sales.
- **Trade-off:** Slightly higher miss frequency during heavy write storms in exchange for strong freshness guarantees and zero stale-seat UI confusion.

### 3. Relational `(user_id, key)` Idempotency Store with Payload Fingerprinting
- Checkout idempotency records are persisted in PostgreSQL (`persistence_idempotency_key` with unique constraint on `(user_id, key)`) alongside `request_fingerprint = sha256(f"{reservation_id}:{payment_provider}")`.
- Matching replays return `200 OK` with `X-Idempotent-Replay: true` without invoking `gateway.charge()`.
- Mismatched payload reuse fails fast with `409 Conflict (IDEMPOTENCY_CONFLICT)`.
- **Rejected Alternative:** Redis-only idempotency keys were rejected because Redis eviction or restarts could allow duplicate real-money charges for completed checkouts.

### 4. Strictly Bounded Low-Cardinality Prometheus Labels
- Custom business metrics (`pulseseat_reservations_total`, `pulseseat_checkout_requests_total`, `pulseseat_payment_requests_total`, `pulseseat_payment_duration_seconds`, `pulseseat_seat_map_cache_total`, `pulseseat_orders_refunded_total`) restrict labels to finite enums (`provider`, `operation`, `outcome`, `result`).
- Unbounded identifiers (`user_id`, `event_id`, `seat_id`, `order_id`) are **strictly prohibited** as metric labels and belong exclusively in structured Loki logs and the `RANGE`-partitioned `reservation_audit_events` PostgreSQL table.
