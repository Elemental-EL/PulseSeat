"""PostgreSQL 16 declarative RANGE and HASH partitioning migration.

Gated to `connection.vendor == "postgresql"` so in-memory SQLite pytest suites
remain fast and green while PostgreSQL matches `infra/postgres/init-partitions.sql`.
"""

from __future__ import annotations

from typing import Any

from django.db import migrations

_CREATE_PARTITIONS_SQL = """
CREATE TABLE IF NOT EXISTS reservation_audit_events (
    id             UUID NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL,
    event_type     VARCHAR(64) NOT NULL,
    reservation_id UUID NOT NULL,
    event_id       UUID NOT NULL,
    seat_id        UUID NOT NULL,
    actor_user_id  BIGINT,
    payload        JSONB NOT NULL DEFAULT '{}'::jsonb,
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
"""

_DROP_PARTITIONS_SQL = """
DROP TABLE IF EXISTS seat_hold_partitioned_ledger;
DROP TABLE IF EXISTS reservation_audit_events;
"""


def create_postgres_partitions(apps: Any, schema_editor: Any) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(_CREATE_PARTITIONS_SQL)


def drop_postgres_partitions(apps: Any, schema_editor: Any) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(_DROP_PARTITIONS_SQL)


class Migration(migrations.Migration):
    dependencies = [
        ("persistence", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_postgres_partitions, drop_postgres_partitions),
    ]
