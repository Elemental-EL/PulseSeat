# PulseSeat STRIDE Threat Model

> **Status:** Active (Sprint 2 — Defense-Ready)
> **Scope:** Public ticketing edge, Django/DRF API replicas, Celery async workers, PostgreSQL 16 ledger & partitioned audit trail, Redis 7 distributed locks & seat-map cache.

---

## 1. System Assets & Trust Boundaries

| Zone / Asset | Description | Trust Level |
| :--- | :--- | :--- |
| **Public Client / Bot Traffic** | Anonymous browsers, mobile clients, automated scalpers attempting seat hoarding or replay attacks | Untrusted |
| **Edge DMZ (`infra/nginx/nginx.conf`)** | Reverse proxy, `least_conn` upstream across `backend-1` & `backend-2`, per-IP `limit_req_zone` rate limiter, `X-Request-ID` injection | Semi-trusted edge |
| **API Tier (`backend/src/`)** | Stateless Django 5.1 + DRF replicas enforcing JWT auth, RBAC, BOLA/IDOR guards, security headers, and Clean Architecture boundaries | Trusted internal |
| **Async Worker Tier (`celery-worker`)** | Asynchronous email/QR confirmation dispatch and periodic `expire_stale_reservations_task` reclamation | Trusted internal |
| **Data Tier (`postgres`, `redis`)** | PostgreSQL 16 relational ledger + declaratively partitioned `reservation_audit_events` & `seat_hold_partitioned_ledger`; Redis 7 Lua locks + seat-map proxy cache | Trusted internal (unexposed ports) |

---

## 2. Data-Flow Overview

```text
[Public Client / Bot]
        |  HTTPS/HTTP + Bearer JWT + Idempotency-Key + X-Request-ID
        v
[Nginx Reverse Proxy & Rate Limiter]  (Trust Boundary 1: Edge DMZ)
        |  least_conn -> backend-1 / backend-2
        v
[RequestContextAndSecurityMiddleware -> DRF APIView -> Composition Root Use Case]
        |                                     |
        | Distributed Lock + Cache Proxy      | Optimistic Lock + Idempotency Store + Audit Writer
        v                                     v
[Redis 7 (SET NX EX / Lua / SeatMap)]  [PostgreSQL 16 (Tables + RANGE/HASH Partitions)]
                                              |
                                              v  (OrderPaid / OrderRefunded)
                                       [Celery Worker -> Notifications & Expiry Sweeps]
```

---

## 3. STRIDE Analysis & Concrete Mitigations

| Category | Flash-Sale Threat Scenario | Affected Component | Implemented Mitigation Control | Verification Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **S**poofing | Forged credentials, expired/tampered JWTs, or self-registration as `ADMIN` | `/api/v1/auth/*` | Short-lived signed JWT access tokens (`SIMPLE_JWT`, 30m access / 7d refresh); `RegisterRequestSerializer` restricts public registration to `CUSTOMER`/`ORGANIZER` only; `custom_exception_handler` forces `401 Unauthorized` on auth failures | `tests/integration/test_auth_api.py` |
| **T**ampering | Client alters ticket price, seat status, or replays a checkout `Idempotency-Key` with modified payload | `CheckoutReservationUseCase`, `Money` VO, `Order` | Authoritative server-side price lookup from `Seat.price` (`Money` integer cents); GoF `SeatState` machine blocks illegal transitions; `IdempotencyStore` stores SHA-256 fingerprint `(reservation_id:payment_provider)` scoped to `(user_id, key)` and returns `409 IDEMPOTENCY_CONFLICT` on mismatch; optimistic `version` update guard on `SeatModel` | `tests/unit/test_order_and_checkout.py`, `tests/unit/test_value_objects.py`, `tests/unit/test_seat_state_machine.py`, `tests/integration/test_checkout_orders_and_analytics_api.py` |
| **R**epudiation | Disputed seat hold expiry, double-charge claim, or unauthorized refund dispute | All state-changing use cases & `DjangoAuditWriter` | Every domain event emits structured JSON via `StructuredAuditObserver` correlated with `X-Request-ID` (`structlog.contextvars`) AND persists durably via `PersistentAuditObserver` into `AuditLogModel` and PostgreSQL `RANGE`-partitioned `reservation_audit_events` | `tests/integration/test_checkout_orders_and_analytics_api.py` (`AuditLogModel` assertions) |
| **I**nformation Disclosure | Stack trace leakage, MIME sniffing, clickjacking, or high-cardinality metric scraping leakage | `prod.py`, `RequestContextAndSecurityMiddleware`, `metrics.py` | `DEBUG = False` and mandatory `DJANGO_SECRET_KEY` check in `prod.py`; middleware emits `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`; uniform error envelope hides internal tracebacks; Prometheus labels strictly exclude PII/UUIDs (`user_id`, `event_id`, `seat_id`) | `tests/integration/test_checkout_orders_and_analytics_api.py` (headers & `/metrics` assertions) |
| **D**enial of Service | Flash-sale bot flood hoarding seats, exhausting DB reads, or causing duplicate charges | Nginx `/api/`, `ReserveSeatUseCase`, `CachedSeatRepositoryProxy`, `RedisLockManager` | Edge `limit_req_zone` (`20r/s`, burst `40`, HTTP `429`); anti-scalping `max_active_holds_per_event` cap (`429 RESERVATION_LIMIT_EXCEEDED`); Redis `SET NX EX` + atomic Lua compare-and-delete locks; `CachedSeatRepositoryProxy` (TTL 30s, write-through invalidation, graceful Redis fallback); periodic `expire_stale_reservations_task` | `tests/unit/test_seat_cache_proxy.py`, `tests/unit/test_order_and_checkout.py`, `tests/integration/test_checkout_orders_and_analytics_api.py`, `tests/load/locustfile.py` |
| **E**levation of Privilege | Customer creating events, viewing organizer revenue, or reading/cancelling/refunding another user's reservation/order (BOLA/IDOR) | `CreateEventWithSeatsUseCase`, `CancelReservationUseCase`, `GetOrderDetailUseCase`, `RefundOrderUseCase`, `GetOrganizerAnalyticsUseCase` | Explicit RBAC and ownership verification inside every use case (not solely UI-gated): customers receive `403 PERMISSION_DENIED` on event creation, organizer analytics, other users' reservations, order details, and refunds | `tests/integration/test_events_and_reservations_api.py`, `tests/integration/test_checkout_orders_and_analytics_api.py` |
