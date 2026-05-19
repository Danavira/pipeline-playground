"""
Silver layer: reads Parquet files from MinIO bronze bucket and inserts them
into ClickHouse raw tables, tracking which files have already been loaded.

Run with: python -m batch_elt.load.clickhouse_loader

Environment variables:
    MINIO_ENDPOINT, MINIO_ACCESS_KEY, MINIO_SECRET_KEY
    MINIO_BUCKET              (default: bronze)
    CLICKHOUSE_HOST, CLICKHOUSE_PORT, CLICKHOUSE_USER, CLICKHOUSE_PASSWORD
    CLICKHOUSE_DATABASE       (default: bis_raw)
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

CREATE_SERIES_TABLE = """
CREATE TABLE IF NOT EXISTS {database}.bis_series
(
    id                   String,
    series_key           String,
    freq                 String,
    freq_label           String,
    measure              String,
    measure_label        String,
    position             String,
    position_label       String,
    instrument           String,
    instrument_label     String,
    denomination         String,
    denomination_label   String,
    currency_type        String,
    currency_type_label  String,
    parent_country       String,
    parent_country_label String,
    rep_bank_type        String,
    rep_bank_type_label  String,
    rep_country          String,
    rep_country_label    String,
    cp_sector            String,
    cp_sector_label      String,
    cp_country           String,
    cp_country_label     String,
    pos_type             String,
    pos_type_label       String,
    time_format          Nullable(String),
    time_format_label    Nullable(String),
    collection           Nullable(String),
    collection_label     Nullable(String),
    org_visibility       Nullable(String),
    org_visibility_label Nullable(String),
    created_at           DateTime64(3, 'UTC'),
    updated_at           DateTime64(3, 'UTC'),
    _loaded_at           DateTime64(3, 'UTC') DEFAULT now64()
)
ENGINE = ReplacingMergeTree(updated_at)
ORDER BY series_key
"""

CREATE_OBSERVATIONS_TABLE = """
CREATE TABLE IF NOT EXISTS {database}.bis_observations
(
    id             String,
    series_id      String,
    series_key     String,
    period         String,
    period_year    UInt16,
    period_quarter UInt8,
    period_date    Date,
    value          Nullable(Float64),
    created_at     DateTime64(3, 'UTC'),
    updated_at     DateTime64(3, 'UTC'),
    _loaded_at     DateTime64(3, 'UTC') DEFAULT now64()
)
ENGINE = ReplacingMergeTree(updated_at)
PARTITION BY period_year
ORDER BY (series_key, period)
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

# Map MinIO path prefix → ClickHouse table name
TABLE_PREFIXES = {
    "bis_series":       "bis_series",
    "bis_observations": "bis_observations",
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

        # Add _loaded_at column.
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
    ch_client.command(CREATE_SERIES_TABLE.format(database=ch_cfg.database))
    ch_client.command(CREATE_OBSERVATIONS_TABLE.format(database=ch_cfg.database))
    ch_client.command(CREATE_FILE_LOADS_TABLE.format(database=ch_cfg.database))

    total = 0
    for prefix, table in TABLE_PREFIXES.items():
        total += _load_table(minio_client, ch_client, minio_cfg, ch_cfg, prefix, table)

    elapsed = (datetime.now(timezone.utc) - started_at).total_seconds()
    log.info("Silver load complete  total_rows=%d  elapsed=%.1fs", total, elapsed)


if __name__ == "__main__":
    main()
