"""
Silver layer: reads Parquet files from MinIO bronze bucket and inserts them
into ClickHouse raw tables, tracking which files have already been loaded.

Run with: python -m batch_elt.load.clickhouse_loader

Environment variables:
    MINIO_ENDPOINT, MINIO_ACCESS_KEY, MINIO_SECRET_KEY
    MINIO_BUCKET              (default: bronze)
    CLICKHOUSE_HOST, CLICKHOUSE_PORT, CLICKHOUSE_USER, CLICKHOUSE_PASSWORD
    CLICKHOUSE_DATABASE       (default: playground_raw)
"""

import io
import logging
import sys
from datetime import datetime, timezone

import clickhouse_connect
import polars as pl
from minio import Minio

from batch_elt.config.settings import ClickHouseConfig, MinIOConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("silver_loader")

# ---------------------------------------------------------------------------
# ClickHouse DDL
# ---------------------------------------------------------------------------
CREATE_DATABASE = "CREATE DATABASE IF NOT EXISTS {database}"

CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS {database}.users
(
    id          String,
    email       String,
    is_premium  UInt8,
    created_at  DateTime64(3, 'UTC'),
    updated_at  DateTime64(3, 'UTC'),
    _loaded_at  DateTime64(3, 'UTC') DEFAULT now64()
)
ENGINE = ReplacingMergeTree(updated_at)
ORDER BY id
"""

CREATE_PERSONAS_TABLE = """
CREATE TABLE IF NOT EXISTS {database}.personas
(
    id                      String,
    name                    String,
    category                String,
    system_prompt           String,
    base_template_modifiers Nullable(String),
    is_active               UInt8,
    created_at              DateTime64(3, 'UTC'),
    updated_at              DateTime64(3, 'UTC'),
    _loaded_at              DateTime64(3, 'UTC') DEFAULT now64()
)
ENGINE = ReplacingMergeTree(updated_at)
ORDER BY id
"""

CREATE_GENERATED_TASKS_TABLE = """
CREATE TABLE IF NOT EXISTS {database}.generated_tasks
(
    id          Int64,
    persona_id  String,
    day_number  Int32,
    title       String,
    description String,
    created_at  DateTime64(3, 'UTC'),
    _loaded_at  DateTime64(3, 'UTC') DEFAULT now64()
)
ENGINE = ReplacingMergeTree(created_at)
ORDER BY (persona_id, day_number)
"""

CREATE_USER_ACTIVITY_TABLE = """
CREATE TABLE IF NOT EXISTS {database}.user_activity
(
    id           Int64,
    user_id      String,
    persona_id   String,
    day_number   Int32,
    completed_at DateTime64(3, 'UTC'),
    _loaded_at   DateTime64(3, 'UTC') DEFAULT now64()
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(completed_at)
ORDER BY (persona_id, completed_at)
"""

CREATE_FILE_LOADS_TABLE = """
CREATE TABLE IF NOT EXISTS {database}._elt_file_loads
(
    table_name  String,
    minio_path  String,
    loaded_at   DateTime64(3, 'UTC') DEFAULT now64()
)
ENGINE = ReplacingMergeTree(loaded_at)
ORDER BY (table_name, minio_path)
"""

LOADED_FILES_QUERY = """
SELECT minio_path FROM {database}._elt_file_loads
WHERE table_name = '{table_name}'
"""

RECORD_LOAD = """
INSERT INTO {database}._elt_file_loads (table_name, minio_path)
VALUES ('{table_name}', '{minio_path}')
"""

# MinIO path prefix → ClickHouse table name
TABLE_PREFIXES = {
    "users":           "users",
    "personas":        "personas",
    "generated_tasks": "generated_tasks",
    "user_activity":   "user_activity",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _list_parquet_objects(client: Minio, bucket: str, prefix: str) -> list[str]:
    objects = client.list_objects(bucket, prefix=prefix, recursive=True)
    return [obj.object_name for obj in objects if obj.object_name.endswith(".parquet")]


def _download_parquet(client: Minio, bucket: str, object_name: str) -> pl.DataFrame:
    response = client.get_object(bucket, object_name)
    try:
        buf = io.BytesIO(response.read())
    finally:
        response.close()
        response.release_conn()
    return pl.read_parquet(buf)


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------
def _load_table(
    minio_client: Minio,
    ch_client: clickhouse_connect.driver.Client,
    minio_cfg: MinIOConfig,
    ch_cfg: ClickHouseConfig,
    table_prefix: str,
    ch_table: str,
) -> int:
    loaded_result = ch_client.query(
        LOADED_FILES_QUERY.format(database=ch_cfg.database, table_name=ch_table)
    )
    already_loaded: set[str] = {row[0] for row in loaded_result.result_rows}

    all_objects = _list_parquet_objects(minio_client, minio_cfg.bucket, f"{table_prefix}/")
    pending = [o for o in all_objects if o not in already_loaded]

    if not pending:
        log.info("No new files for %s", ch_table)
        return 0

    log.info("Loading %d new file(s) into %s.%s", len(pending), ch_cfg.database, ch_table)
    total_rows = 0

    for object_name in pending:
        log.info("Loading %s", object_name)
        df = _download_parquet(minio_client, minio_cfg.bucket, object_name)

        df = df.with_columns(
            pl.lit(datetime.now(timezone.utc)).alias("_loaded_at")
        )

        ch_client.insert_df(f"{ch_cfg.database}.{ch_table}", df.to_pandas())

        ch_client.command(
            RECORD_LOAD.format(
                database=ch_cfg.database,
                table_name=ch_table,
                minio_path=object_name,
            )
        )

        total_rows += len(df)
        log.info("Loaded %s: rows=%d", object_name, len(df))

    return total_rows


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    minio_cfg = MinIOConfig.from_env()
    ch_cfg = ClickHouseConfig.from_env()

    minio_client = Minio(
        endpoint=minio_cfg.endpoint,
        access_key=minio_cfg.access_key,
        secret_key=minio_cfg.secret_key,
        secure=minio_cfg.secure,
    )

    ch_client = clickhouse_connect.get_client(
        host=ch_cfg.host,
        port=ch_cfg.port,
        username=ch_cfg.user,
        password=ch_cfg.password,
    )

    log.info("Silver load started  database=%s", ch_cfg.database)
    started_at = datetime.now(timezone.utc)

    ch_client.command(CREATE_DATABASE.format(database=ch_cfg.database))
    ch_client.command(CREATE_USERS_TABLE.format(database=ch_cfg.database))
    ch_client.command(CREATE_PERSONAS_TABLE.format(database=ch_cfg.database))
    ch_client.command(CREATE_GENERATED_TASKS_TABLE.format(database=ch_cfg.database))
    ch_client.command(CREATE_USER_ACTIVITY_TABLE.format(database=ch_cfg.database))
    ch_client.command(CREATE_FILE_LOADS_TABLE.format(database=ch_cfg.database))

    total = 0
    for prefix, table in TABLE_PREFIXES.items():
        total += _load_table(minio_client, ch_client, minio_cfg, ch_cfg, prefix, table)

    elapsed = (datetime.now(timezone.utc) - started_at).total_seconds()
    log.info("Silver load complete  total_rows=%d  elapsed=%.1fs", total, elapsed)


if __name__ == "__main__":
    main()
