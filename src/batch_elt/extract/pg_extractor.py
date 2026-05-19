"""
Bronze layer: extracts incremental changes from PostgreSQL and writes
Parquet files to MinIO, partitioned by extraction date.

Tracks progress via the _elt_watermarks table in PostgreSQL.

Run with: python -m batch_elt.extract.pg_extractor

Environment variables:
    PG_HOST, PG_PORT, PG_DBNAME, PG_USER, PG_PASSWORD
    MINIO_ENDPOINT, MINIO_ACCESS_KEY, MINIO_SECRET_KEY
    MINIO_BUCKET          (default: bronze)
    EXTRACT_BATCH_SIZE    rows per Parquet file (default: 50000)
"""

import io
import logging
import os
import sys
from datetime import datetime, timezone
from uuid import uuid4

import polars as pl
import psycopg
from minio import Minio
from minio.error import S3Error

from batch_elt.config.settings import MinIOConfig, PostgresConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("bronze_extractor")

EXTRACT_BATCH_SIZE = int(os.getenv("EXTRACT_BATCH_SIZE", "50000"))

# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------
GET_WATERMARK = """
SELECT last_extracted_at FROM _elt_watermarks WHERE table_name = %s
"""

UPDATE_WATERMARK = """
UPDATE _elt_watermarks SET last_extracted_at = %s WHERE table_name = %s
"""

EXTRACT_SERIES = """
SELECT
    id::text, series_key, freq, freq_label, measure, measure_label,
    position, position_label, instrument, instrument_label,
    denomination, denomination_label, currency_type, currency_type_label,
    parent_country, parent_country_label, rep_bank_type, rep_bank_type_label,
    rep_country, rep_country_label, cp_sector, cp_sector_label,
    cp_country, cp_country_label, pos_type, pos_type_label,
    time_format, time_format_label, collection, collection_label,
    org_visibility, org_visibility_label,
    created_at, updated_at
FROM bis_series
WHERE updated_at > %s
ORDER BY updated_at ASC
"""

EXTRACT_OBSERVATIONS = """
SELECT
    id::text, series_id::text, series_key, period,
    period_year, period_quarter, period_date,
    value, created_at, updated_at
FROM bis_observations
WHERE updated_at > %s
ORDER BY updated_at ASC
"""


# ---------------------------------------------------------------------------
# MinIO helpers
# ---------------------------------------------------------------------------
def _ensure_bucket(client: Minio, bucket: str) -> None:
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)
        log.info("Created MinIO bucket: %s", bucket)


def _upload_parquet(
    client: Minio,
    bucket: str,
    object_name: str,
    df: pl.DataFrame,
) -> None:
    buf = io.BytesIO()
    df.write_parquet(buf, compression="snappy")
    size = buf.tell()
    buf.seek(0)
    client.put_object(
        bucket_name=bucket,
        object_name=object_name,
        data=buf,
        length=size,
        content_type="application/octet-stream",
    )
    log.info("Uploaded s3://%s/%s  rows=%d  bytes=%d", bucket, object_name, len(df), size)


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------
def _extract_table(
    pg_conn: psycopg.Connection,
    minio_client: Minio,
    cfg_minio: MinIOConfig,
    table_name: str,
    query: str,
    run_id: str,
    extraction_dt: str,
) -> tuple[int, datetime]:
    """Returns (row_count, max_updated_at)."""
    watermark: datetime
    with pg_conn.cursor() as cur:
        cur.execute(GET_WATERMARK, (table_name,))
        row = cur.fetchone()
        watermark = row[0]  # type: ignore[index]

    log.info("Extracting %s since %s", table_name, watermark.isoformat())

    total_rows = 0
    max_updated_at = watermark
    part = 0

    with pg_conn.cursor() as cur:
        cur.execute(query, (watermark,))
        columns = [desc[0] for desc in cur.description]  # type: ignore[union-attr]

        while True:
            batch = cur.fetchmany(EXTRACT_BATCH_SIZE)
            if not batch:
                break

            df = pl.DataFrame(
                [dict(zip(columns, row)) for row in batch],
                infer_schema_length=1000,
            )

            # Track the latest updated_at in this batch.
            if "updated_at" in df.columns:
                batch_max = df["updated_at"].max()
                if batch_max and batch_max > max_updated_at:
                    max_updated_at = batch_max  # type: ignore[assignment]

            object_name = (
                f"{table_name}/dt={extraction_dt}/run_id={run_id}/part-{part:04d}.parquet"
            )
            _upload_parquet(minio_client, cfg_minio.bucket, object_name, df)

            total_rows += len(df)
            part += 1

    log.info("Extracted %s: rows=%d  parts=%d", table_name, total_rows, part)
    return total_rows, max_updated_at


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    pg_cfg = PostgresConfig.from_env()
    minio_cfg = MinIOConfig.from_env()

    minio_client = Minio(
        endpoint=minio_cfg.endpoint,
        access_key=minio_cfg.access_key,
        secret_key=minio_cfg.secret_key,
        secure=minio_cfg.secure,
    )
    _ensure_bucket(minio_client, minio_cfg.bucket)

    run_id = str(uuid4())
    extraction_dt = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    log.info("Bronze extraction started  run_id=%s  dt=%s", run_id, extraction_dt)
    started_at = datetime.now(timezone.utc)

    with psycopg.connect(pg_cfg.dsn) as pg_conn:
        for table_name, query in [
            ("bis_series", EXTRACT_SERIES),
            ("bis_observations", EXTRACT_OBSERVATIONS),
        ]:
            rows, new_watermark = _extract_table(
                pg_conn, minio_client, minio_cfg,
                table_name, query, run_id, extraction_dt,
            )
            if rows > 0:
                with pg_conn.cursor() as cur:
                    cur.execute(UPDATE_WATERMARK, (new_watermark, table_name))
                pg_conn.commit()
                log.info("Watermark updated: %s → %s", table_name, new_watermark.isoformat())

    elapsed = (datetime.now(timezone.utc) - started_at).total_seconds()
    log.info("Bronze extraction complete  run_id=%s  elapsed=%.1fs", run_id, elapsed)


if __name__ == "__main__":
    main()
