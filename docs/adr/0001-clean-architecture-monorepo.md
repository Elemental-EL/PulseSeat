# ADR 0001: Clean Architecture Monorepo with Explicit Composition Root

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** PulseSeat Architecture Team (`@elyar`, `@bahar`, `@maedeh`, `@andia`)

## Context

PulseSeat must handle extreme flash-sale concurrency spikes without double-selling seats, while satisfying Software Engineering II standards for testability, maintainability, SOLID design, GoF design patterns, horizontal scalability, and clear team ownership across four engineers.

Tightly coupling business invariants (seat state transitions, reservation TTL rules, pricing invariants) directly to Django ORM models, DRF views, Redis clients, or Celery tasks makes unit testing slow, obscures domain invariants, and violates the Dependency Inversion Principle (DIP).

## Decision

1. **Monorepo Topology:** Host `backend/`, `frontend/`, `infra/`, and `docs/` in a single repository governed by strict `.github/CODEOWNERS` paths and automated OpenAPI 3.1 contract generation (`drf-spectacular` -> `openapi-typescript`).
2. **Concentric Clean Architecture in `backend/src/`:**
   - `domain/`: Pure Python 3.12 entities, frozen value objects, GoF State machine abstractions, domain exceptions, and abstract ports (`ABC`). **Zero external framework or driver imports.**
   - `application/`: Use-case interactors and immutable DTOs orchestrating domain objects via injected abstract ports. Depends exclusively on `domain/`.
   - `infrastructure/`: Concrete adapters for Django ORM (`persistence/`), Redis locks & caching proxies (`cache/`), payment gateway strategies/adapters (`payments/`), Celery event dispatch (`messaging/`), and `structlog` JSON telemetry (`logging/`).
   - `presentation/`: Thin DRF HTTP views, serializers, URL routing, and OpenAPI schema annotations.
   - `composition/`: Explicit Composition Root (`container.py`) wiring concrete adapters into use-case constructors. Service Locator patterns are banned.
3. **Automated Architecture Fitness Function:** Enforce the pure-domain rule on every pull request using Python's `ast` module in `backend/tests/unit/test_architecture_boundaries.py`.

## Consequences

- **Positive:** Domain and application layers execute unit tests in milliseconds without database or broker spin-up; payment providers, lock managers, and repositories can be swapped cleanly via constructor injection; parallel frontend/backend work proceeds safely against versioned OpenAPI schemas.
- **Negative / Trade-off:** Requires explicit mapping between Django ORM persistence models and pure domain entities, increasing boilerplate compared to Active Record CRUD views.
