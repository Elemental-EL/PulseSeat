# PulseSeat

High-concurrency flash-sale event ticketing and seat reservation platform engineered under strict **Clean Architecture**, **SOLID / DIP** with an explicit **Composition Root**, **PostgreSQL 16 Declarative Partitioning**, **Redis 7 Distributed Locking**, **Nginx Load Balancing (`least_conn`)**, and full **Prometheus / Grafana / Loki** observability.

---

## Architecture Overview

```text
+-------------------------------------------------------------------+
|                        Nginx Load Balancer                        |
|          least_conn upstream (backend-1:8000, backend-2:8000)     |
|                    + limit_req_zone rate limiting                 |
+-----------------+-----------------------------------+-------------+
                  | /                                 | /api/, /admin/, /metrics
                  v                                   v
      +-----------------------+           +-----------------------+
      |   Next.js Frontend    |           |  Django 5.1 + DRF API |
      | App Router · Strict TS|           |  2x Stateless Replicas|
      +-----------------------+           +-----------+-----------+
                                                      |
        +---------------------------------------------+
        | Clean Architecture Concentric Dependency Rule (Inward Only)
        |
        |   presentation/  -->  application/  -->  domain/ (100% Pure Python)
        |                                            ^
        |   composition/container.py  -->  infrastructure/ (Postgres, Redis, Celery)
```

### Key Architectural Invariants
1. **Pure Domain Core (`backend/src/domain/`):** Zero imports from `django`, `rest_framework`, `celery`, `redis`, or `psycopg`. Enforced automatically on every CI run via AST static analysis in `backend/tests/unit/test_architecture_boundaries.py`.
2. **Explicit Composition Root (`backend/src/composition/container.py`):** Concrete infrastructure adapters are bound to abstract domain ports (`ABC`) strictly via constructor injection. Service Locator patterns are prohibited.
3. **Contract-First API Sync:** `drf-spectacular` exports an OpenAPI 3.1 contract (`make schema`) consumed by `openapi-typescript` (`make types`) to enforce end-to-end compile-time type safety across Django and Next.js.

---

## Monorepo Layout & Ownership

| Path | Responsibility | Code Owner |
| :--- | :--- | :--- |
| `/backend/` | Clean Architecture Python 3.12 / Django 5.1 / DRF / Celery backend | `@elyar` |
| `/docs/` | ADRs, STRIDE threat model, OpenAPI 3.1 contract output | `@elyar` |
| `/frontend/src/app/(public)/`, `/frontend/src/components/events/` | Events catalog, interactive seat map, reservation checkout | `@bahar` |
| `/frontend/src/app/(portal)/`, `/frontend/src/components/portal/` | Authentication, ticket wallet/orders, organizer/admin portal | `@andia` |
| `/infra/`, `/.github/`, `/docker-compose*.yml`, `/**/Dockerfile` | Nginx LB, Postgres partitioning, Observability, Docker, CI/CD | `@maedeh` |

---

## Quickstart

### 1. Docker Compose Stack (Nginx LB + 2x Backend + Celery + Postgres 16 + Redis 7 + Next.js)
```bash
cp .env.example .env
make up
```
- **Web UI (via Nginx):** `http://localhost/`
- **Load-Balanced Health Endpoint:** `http://localhost/api/v1/health/` (refresh repeatedly to observe `"instance"` alternate across `backend-1` and `backend-2`)
- **OpenAPI Swagger UI:** `http://localhost/api/docs/`

### 2. Full Stack + Observability (Prometheus + Grafana + Loki + Promtail)
```bash
make up-obs
```
- **Prometheus:** `http://localhost:9090`
- **Grafana:** `http://localhost:3001`

### 3. Local Verification Commands
```bash
make lint
make test-backend
make schema
make types
```
