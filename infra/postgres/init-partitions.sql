-- =============================================================================
-- PulseSeat PostgreSQL 16 Declarative Partitioning Initialization Script
-- Mounted at: /docker-entrypoint-initdb.d/01-init-partitions.sql
--
-- Kept 100% consistent with Django migration:
--   backend/src/infrastructure/persistence/migrations/0002_postgres_declarative_partitions.py
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. RANGE Partitioning for Append-Heavy Reservation Audit Events
CREATE TABLE IF NOT EXISTS reservation_audit_events (
    id            UUID NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL,
    event_type    VARCHAR(64) NOT NULL,
    reservation_id UUID NOT NULL,
    event_id      UUID NOT NULL,
    seat_id       UUID NOT NULL,
    actor_user_id BIGINT,
    payload       JSONB NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (created_at, id)
) PARTITION BY RANGE (created_at);

CREATE TABLE IF NOT EXISTS reservation_audit_events_2026_12
    PARTITION OF reservation_audit_events
    FOR VALUES FROM ('2026-12-01 00:00:00+00') TO ('2027-01-01 00:00:00+00');

CREATE TABLE IF NOT EXISTS reservation_audit_events_2027_01
    PARTITION OF reservation_audit_events
    FOR VALUES FROM ('2027-01-01 00:00:00+00') TO ('2027-02-01 00:00:00+00');

CREATE TABLE IF NOT EXISTS reservation_audit_events_2027_02
    PARTITION OF reservation_audit_events
    FOR VALUES FROM ('2027-02-01 00:00:00+00') TO ('2027-03-01 00:00:00+00');

CREATE TABLE IF NOT EXISTS reservation_audit_events_default
    PARTITION OF reservation_audit_events DEFAULT;

-- 2. HASH Partitioning for High-Concurrency Seat Hold Ledger keyed by event_id
CREATE TABLE IF NOT EXISTS seat_hold_partitioned_ledger (
    id         UUID NOT NULL,
    event_id   UUID NOT NULL,
    seat_id    UUID NOT NULL,
    user_id    BIGINT NOT NULL,
    status     VARCHAR(16) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (event_id, id)
) PARTITION BY HASH (event_id);

CREATE TABLE IF NOT EXISTS seat_hold_partitioned_ledger_p0
    PARTITION OF seat_hold_partitioned_ledger
    FOR VALUES WITH (MODULUS 4, REMAINDER 0);

CREATE TABLE IF NOT EXISTS seat_hold_partitioned_ledger_p1
    PARTITION OF seat_hold_partitioned_ledger
    FOR VALUES WITH (MODULUS 4, REMAINDER 1);

CREATE TABLE IF NOT EXISTS seat_hold_partitioned_ledger_p2
    PARTITION OF seat_hold_partitioned_ledger
    FOR VALUES WITH (MODULUS 4, REMAINDER 2);

CREATE TABLE IF NOT EXISTS seat_hold_partitioned_ledger_p3
    PARTITION OF seat_hold_partitioned_ledger
    FOR VALUES WITH (MODULUS 4, REMAINDER 3);
