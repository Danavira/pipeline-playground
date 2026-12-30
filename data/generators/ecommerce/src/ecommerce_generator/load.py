"""Loads generated rows into PostgreSQL in a single transaction."""

from collections.abc import Iterable, Sequence
from pathlib import Path

import psycopg
from psycopg import sql

from ecommerce_generator.dataset import TABLES

# schema.sql sits at the project root, so run from a checkout or an editable
# install, which is what `uv run` uses.
SCHEMA_FILE = Path(__file__).resolve().parents[2] / "schema.sql"


class TargetError(Exception):
    """The target schema isn't in a state that is safe to load into."""


def load(
    dsn: str,
    target_schema: str,
    create_schema: bool,
    batches: Iterable[tuple[str, Sequence[tuple]]],
) -> dict[str, int]:
    """Load every batch and return the row count per table.

    Everything, including the DDL, runs in one transaction: any error rolls it
    all back and leaves the target as it was.
    """
    counts = dict.fromkeys(TABLES, 0)
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        _prepare_target(cur, target_schema, create_schema)
        for table, rows in batches:
            _copy(cur, table, rows)
            counts[table] += len(rows)
    return counts


def _prepare_target(cur: psycopg.Cursor, schema: str, create: bool) -> None:
    existing = _existing_tables(cur, schema)
    if create and existing:
        raise TargetError(
            f"schema {schema!r} already has {', '.join(existing)}. Use another "
            "--target-schema, drop the tables, or pass --no-create-schema to "
            "load into empty tables."
        )
    if not create:
        missing = [table for table in TABLES if table not in existing]
        if missing:
            raise TargetError(f"schema {schema!r} is missing {', '.join(missing)}.")

    name = sql.Identifier(schema)
    if create and not _schema_exists(cur, schema):
        cur.execute(sql.SQL("CREATE SCHEMA {}").format(name))
    # Only the target is on the path, so nothing can land in another schema.
    cur.execute(sql.SQL("SET LOCAL search_path TO {}").format(name))

    if create:
        cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
        return
    for table in TABLES:
        cur.execute(
            sql.SQL("SELECT EXISTS (SELECT 1 FROM {})").format(sql.Identifier(table))
        )
        if cur.fetchone()[0]:
            raise TargetError(f"table {schema}.{table} already has rows.")


def _schema_exists(cur: psycopg.Cursor, schema: str) -> bool:
    cur.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", (schema,))
    return cur.fetchone() is not None


def _existing_tables(cur: psycopg.Cursor, schema: str) -> list[str]:
    cur.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = %s"
        " AND tablename = ANY(%s) ORDER BY tablename",
        (schema, list(TABLES)),
    )
    return [name for (name,) in cur]


def _copy(cur: psycopg.Cursor, table: str, rows: Sequence[tuple]) -> None:
    statement = sql.SQL("COPY {} ({}) FROM STDIN").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, TABLES[table]._fields)),
    )
    with cur.copy(statement) as copy:
        for row in rows:
            copy.write_row(row)
