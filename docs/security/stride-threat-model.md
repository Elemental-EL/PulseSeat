# PulseSeat STRIDE Threat Model (Template)

> **Status:** Scaffold Template — populate data-flow diagrams (DFDs), trust boundaries, and concrete mitigation controls as feature phases land.

## 1. System Assets & Trust Boundaries
- **Public Untrusted Zone:** Anonymous browsers, automated scalper bots, external payment webhook senders.
- **Edge DMZ (`infra/nginx`):** Reverse proxy, `least_conn` load balancer, `limit_req_zone` rate limiter, request ID injection.
- **Application Tier (`backend-1`, `backend-2`, `celery-worker`, `frontend`):** Stateless containers executing on internal Docker network `pulseseat_net`.
- **Data Tier (`postgres`, `redis`):** Partitioned relational ledger + distributed lock / ephemeral hold store (unexposed to host/public network).

## 2. STRIDE Matrix

| Category | Flash-Sale Threat Scenario | Target Component | Planned Mitigation Control | Verification |
| :--- | :--- | :--- | :--- | :--- |
| **S**poofing | Token forgery or payment webhook spoofing | `/api/v1/`, Payment Webhook Adapter | Short-lived signed JWTs / HMAC-SHA256 webhook signature verification | Integration auth tests |
| **T**ampering | Client-side manipulation of ticket price or seat ID payload | Checkout DTO / DRF Serializer | Server-side authoritative pricing lookup (`Money` VO); immutable order ledger | Boundary unit tests |
| **R**epudiation | Disputed seat hold expiration or payment capture | Reservation & Order Use Cases | Structured JSON audit trail (`structlog` + `X-Request-ID`) shipped to Loki | Log schema assertions |
| **I**nformation Disclosure | Leakage of stack traces, secrets, or PII across tenants | Django Prod Settings / Logs | `DEBUG=False` in prod, secret env injection, PII redaction processor in `structlog` | CI secret/config checks |
| **D**enial of Service | Flash-sale bot flood exhausting DB connections or hoarding seats | Nginx `/api/` & Seat Hold Flow | Nginx `limit_req_zone`, Redis TTL seat hold caps per user, bounded DB pool | Locust load test suite |
| **E**levation of Privilege | Regular attendee invoking organizer/admin seat inventory mutations | `(portal)/admin` & DRF Permissions | Explicit RBAC permission classes on presentation layer + ownership checks | RBAC integration suite |
