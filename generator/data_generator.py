"""
BIS Locational Banking Statistics — data generator.

Reads the wide-format BIS LBS CSV from DATA_CSV_PATH, streams one series row
per second into PostgreSQL, and batch-inserts all non-null observations for
each series in the same transaction.

Environment variables:
    PG_HOST             Postgres host           (required)
    PG_PORT             Postgres port           (default: 5432)
    PG_DBNAME           Postgres database       (required)
    PG_USER             Postgres user           (required)
    PG_PASSWORD         Postgres password       (required)
    DATA_CSV_PATH       Path to BIS CSV file    (default: /data/WS_LBS_D_PUB_csv_col.csv)
    SLEEP_INTERVAL      Seconds between rows    (default: 1.0)
"""

import csv
import logging
import os
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator, Optional
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("bis_generator")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DATA_CSV_PATH = Path(os.getenv("DATA_CSV_PATH", "/data/WS_LBS_D_PUB_csv_col.csv"))
SLEEP_INTERVAL = float(os.getenv("SLEEP_INTERVAL", "1.0"))

PG_DSN = (
    f"host={os.environ['PG_HOST']} "
    f"port={os.getenv('PG_PORT', '5432')} "
    f"dbname={os.environ['PG_DBNAME']} "
    f"user={os.environ['PG_USER']} "
    f"password={os.environ['PG_PASSWORD']}"
)

# ---------------------------------------------------------------------------
# CSV column → PostgreSQL column mapping
# ---------------------------------------------------------------------------
META_COLUMN_MAP: dict[str, str] = {
    "FREQ":                              "freq",
    "Frequency":                         "freq_label",
    "L_MEASURE":                         "measure",
    "Measure":                           "measure_label",
    "L_POSITION":                        "position",
    "Balance sheet position":            "position_label",
    "L_INSTR":                           "instrument",
    "Type of instruments":               "instrument_label",
    "L_DENOM":                           "denomination",
    "Currency denomination":             "denomination_label",
    "L_CURR_TYPE":                       "currency_type",
    "Currency type of reporting country":"currency_type_label",
    "L_PARENT_CTY":                      "parent_country",
    "Parent country":                    "parent_country_label",
    "L_REP_BANK_TYPE":                   "rep_bank_type",
    "Type of reporting institutions":    "rep_bank_type_label",
    "L_REP_CTY":                         "rep_country",
    "Reporting country":                 "rep_country_label",
    "L_CP_SECTOR":                       "cp_sector",
    "Counterparty sector":               "cp_sector_label",
    "L_CP_COUNTRY":                      "cp_country",
    "Counterparty country":              "cp_country_label",
    "L_POS_TYPE":                        "pos_type",
    "Position type":                     "pos_type_label",
    "TIME_FORMAT":                       "time_format",
    "Time Format":                       "time_format_label",
    "COLLECTION":                        "collection",
    "Collection Indicator":              "collection_label",
    "ORG_VISIBILITY":                    "org_visibility",
    "Organisation visibility":           "org_visibility_label",
    "Series":                            "series_key",
}

# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------
CREATE_SERIES_TABLE = """
CREATE TABLE IF NOT EXISTS bis_series (
    id                   UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    series_key           VARCHAR(200) UNIQUE NOT NULL,
    freq                 CHAR(1)      NOT NULL,
    freq_label           TEXT         NOT NULL,
    measure              VARCHAR(5)   NOT NULL,
    measure_label        TEXT         NOT NULL,
    position             VARCHAR(5)   NOT NULL,
    position_label       TEXT         NOT NULL,
    instrument           TEXT         NOT NULL,
    instrument_label     TEXT         NOT NULL,
    denomination         TEXT         NOT NULL,
    denomination_label   TEXT         NOT NULL,
    currency_type        VARCHAR(5)   NOT NULL,
    currency_type_label  TEXT         NOT NULL,
    parent_country       VARCHAR(10)  NOT NULL,
    parent_country_label TEXT         NOT NULL,
    rep_bank_type        VARCHAR(5)   NOT NULL,
    rep_bank_type_label  TEXT         NOT NULL,
    rep_country          VARCHAR(10)  NOT NULL,
    rep_country_label    TEXT         NOT NULL,
    cp_sector            VARCHAR(5)   NOT NULL,
    cp_sector_label      TEXT         NOT NULL,
    cp_country           VARCHAR(10)  NOT NULL,
    cp_country_label     TEXT         NOT NULL,
    pos_type             VARCHAR(5)   NOT NULL,
    pos_type_label       TEXT         NOT NULL,
    time_format          VARCHAR(10),
    time_format_label    TEXT,
    collection           VARCHAR(5),
    collection_label     TEXT,
    org_visibility       VARCHAR(5),
    org_visibility_label TEXT,
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
"""

CREATE_OBSERVATIONS_TABLE = """
CREATE TABLE IF NOT EXISTS bis_observations (
    id             UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    series_id      UUID        NOT NULL REFERENCES bis_series(id) ON DELETE CASCADE,
    series_key     TEXT        NOT NULL,
    period         VARCHAR(10) NOT NULL,
    period_year    SMALLINT    NOT NULL,
    period_quarter SMALLINT    NOT NULL,
    period_date    DATE        NOT NULL,
    value          NUMERIC,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (series_key, period)
);
"""

CREATE_WATERMARKS_TABLE = """
CREATE TABLE IF NOT EXISTS _elt_watermarks (
    table_name        TEXT        PRIMARY KEY,
    last_extracted_at TIMESTAMPTZ NOT NULL DEFAULT '1970-01-01 00:00:00+00'
);
"""

CREATE_OBS_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_bis_obs_series_id   ON bis_observations (series_id);
CREATE INDEX IF NOT EXISTS idx_bis_obs_period_date ON bis_observations (period_date);
CREATE INDEX IF NOT EXISTS idx_bis_obs_updated_at  ON bis_observations (updated_at);
CREATE INDEX IF NOT EXISTS idx_bis_series_updated_at ON bis_series (updated_at);
CREATE INDEX IF NOT EXISTS idx_bis_series_rep_country ON bis_series (rep_country);
"""

INSERT_SERIES = """
INSERT INTO bis_series (
    series_key, freq, freq_label, measure, measure_label,
    position, position_label, instrument, instrument_label,
    denomination, denomination_label, currency_type, currency_type_label,
    parent_country, parent_country_label, rep_bank_type, rep_bank_type_label,
    rep_country, rep_country_label, cp_sector, cp_sector_label,
    cp_country, cp_country_label, pos_type, pos_type_label,
    time_format, time_format_label, collection, collection_label,
    org_visibility, org_visibility_label, created_at, updated_at
) VALUES (
    %(series_key)s, %(freq)s, %(freq_label)s, %(measure)s, %(measure_label)s,
    %(position)s, %(position_label)s, %(instrument)s, %(instrument_label)s,
    %(denomination)s, %(denomination_label)s, %(currency_type)s, %(currency_type_label)s,
    %(parent_country)s, %(parent_country_label)s, %(rep_bank_type)s, %(rep_bank_type_label)s,
    %(rep_country)s, %(rep_country_label)s, %(cp_sector)s, %(cp_sector_label)s,
    %(cp_country)s, %(cp_country_label)s, %(pos_type)s, %(pos_type_label)s,
    %(time_format)s, %(time_format_label)s, %(collection)s, %(collection_label)s,
    %(org_visibility)s, %(org_visibility_label)s, %(created_at)s, %(updated_at)s
)
ON CONFLICT (series_key) DO UPDATE SET updated_at = EXCLUDED.updated_at
RETURNING id
"""

INSERT_OBSERVATION = """
INSERT INTO bis_observations (
    series_id, series_key, period, period_year, period_quarter,
    period_date, value, created_at, updated_at
) VALUES (
    %(series_id)s, %(series_key)s, %(period)s, %(period_year)s, %(period_quarter)s,
    %(period_date)s, %(value)s, %(created_at)s, %(updated_at)s
)
ON CONFLICT (series_key, period) DO NOTHING
"""

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _quarter_to_date(period: str) -> date:
    """'1977-Q4' → date(1977, 10, 1) — first day of the quarter."""
    year_str, q_str = period.split("-")
    quarter = int(q_str[1])
    month = (quarter - 1) * 3 + 1
    return date(int(year_str), month, 1)


def _or_none(value: str) -> Optional[str]:
    stripped = value.strip()
    return stripped if stripped else None


# ---------------------------------------------------------------------------
# CSV streaming
# ---------------------------------------------------------------------------
def stream_csv(path: Path) -> Iterator[dict[str, str]]:
    """Yield one raw CSV row dict at a time without loading the file into memory."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        yield from reader


def _period_columns(row: dict[str, str]) -> list[str]:
    """Return column names that are quarterly period labels (e.g. '1977-Q4')."""
    return [k for k in row if "-Q" in k]


def parse_series(row: dict[str, str]) -> dict:
    now = _utcnow()
    return {
        "series_key":           row["Series"].strip(),
        "freq":                 row["FREQ"].strip(),
        "freq_label":           row["Frequency"].strip(),
        "measure":              row["L_MEASURE"].strip(),
        "measure_label":        row["Measure"].strip(),
        "position":             row["L_POSITION"].strip(),
        "position_label":       row["Balance sheet position"].strip(),
        "instrument":           row["L_INSTR"].strip(),
        "instrument_label":     row["Type of instruments"].strip(),
        "denomination":         row["L_DENOM"].strip(),
        "denomination_label":   row["Currency denomination"].strip(),
        "currency_type":        row["L_CURR_TYPE"].strip(),
        "currency_type_label":  row["Currency type of reporting country"].strip(),
        "parent_country":       row["L_PARENT_CTY"].strip(),
        "parent_country_label": row["Parent country"].strip(),
        "rep_bank_type":        row["L_REP_BANK_TYPE"].strip(),
        "rep_bank_type_label":  row["Type of reporting institutions"].strip(),
        "rep_country":          row["L_REP_CTY"].strip(),
        "rep_country_label":    row["Reporting country"].strip(),
        "cp_sector":            row["L_CP_SECTOR"].strip(),
        "cp_sector_label":      row["Counterparty sector"].strip(),
        "cp_country":           row["L_CP_COUNTRY"].strip(),
        "cp_country_label":     row["Counterparty country"].strip(),
        "pos_type":             row["L_POS_TYPE"].strip(),
        "pos_type_label":       row["Position type"].strip(),
        "time_format":          _or_none(row.get("TIME_FORMAT", "")),
        "time_format_label":    _or_none(row.get("Time Format", "")),
        "collection":           _or_none(row.get("COLLECTION", "")),
        "collection_label":     _or_none(row.get("Collection Indicator", "")),
        "org_visibility":       _or_none(row.get("ORG_VISIBILITY", "")),
        "org_visibility_label": _or_none(row.get("Organisation visibility", "")),
        "created_at":           now,
        "updated_at":           now,
    }


def parse_observations(
    row: dict[str, str],
    series_id: UUID,
    series_key: str,
    period_cols: list[str],
) -> list[dict]:
    now = _utcnow()
    observations: list[dict] = []
    for period in period_cols:
        raw = row.get(period, "").strip()
        if not raw:
            continue
        try:
            value = float(raw)
        except ValueError:
            log.warning("Unparseable value for %s period %s: %r", series_key, period, raw)
            continue
        year_str, q_str = period.split("-")
        quarter = int(q_str[1])
        observations.append(
            {
                "series_id":      series_id,
                "series_key":     series_key,
                "period":         period,
                "period_year":    int(year_str),
                "period_quarter": quarter,
                "period_date":    _quarter_to_date(period),
                "value":          value,
                "created_at":     now,
                "updated_at":     now,
            }
        )
    return observations


# ---------------------------------------------------------------------------
# DB operations
# ---------------------------------------------------------------------------
def ensure_schema(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(CREATE_SERIES_TABLE)
        cur.execute(CREATE_OBSERVATIONS_TABLE)
        cur.execute(CREATE_OBS_INDEXES)
        cur.execute(CREATE_WATERMARKS_TABLE)
        cur.execute(
            """
            INSERT INTO _elt_watermarks (table_name)
            VALUES ('bis_series'), ('bis_observations')
            ON CONFLICT DO NOTHING
            """
        )
    conn.commit()
    log.info("Schema verified.")


def insert_series(conn: psycopg.Connection, series: dict) -> UUID:
    with conn.cursor() as cur:
        cur.execute(INSERT_SERIES, series)
        row = cur.fetchone()
    return row[0]  # type: ignore[index]


def insert_observations(
    conn: psycopg.Connection, observations: list[dict]
) -> int:
    if not observations:
        return 0
    with conn.cursor() as cur:
        cur.executemany(INSERT_OBSERVATION, observations)
    return len(observations)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def _connect() -> psycopg.Connection:
    log.info("Connecting to PostgreSQL...")
    return psycopg.connect(PG_DSN, autocommit=False)


def main() -> None:
    if not DATA_CSV_PATH.exists():
        log.error("CSV not found: %s", DATA_CSV_PATH)
        sys.exit(1)

    conn = _connect()
    ensure_schema(conn)

    log.info(
        "Starting BIS LBS ingestion — source=%s  interval=%.1fs",
        DATA_CSV_PATH,
        SLEEP_INTERVAL,
    )

    period_cols: list[str] = []
    total_series = 0
    total_obs = 0

    for raw_row in stream_csv(DATA_CSV_PATH):
        # Detect period columns from the first row.
        if not period_cols:
            period_cols = _period_columns(raw_row)
            log.info("Detected %d period columns (%s – %s)", len(period_cols), period_cols[0], period_cols[-1])

        try:
            series = parse_series(raw_row)
            series_key = series["series_key"]

            if not series_key:
                log.warning("Skipping row with empty series_key")
                continue

            series_id = insert_series(conn, series)
            obs = parse_observations(raw_row, series_id, series_key, period_cols)
            obs_count = insert_observations(conn, obs)
            conn.commit()

            total_series += 1
            total_obs += obs_count

            if total_series % 1000 == 0:
                log.info(
                    "Progress: series=%d  total_obs=%d", total_series, total_obs
                )

        except Exception as exc:
            log.exception("Failed on series_key=%r: %s", raw_row.get("Series", "?"), exc)
            conn.rollback()
            try:
                conn.close()
            except Exception:
                pass
            log.info("Reconnecting after error...")
            conn = _connect()

        time.sleep(SLEEP_INTERVAL)

    conn.close()
    log.info("Done. Loaded series=%d  observations=%d", total_series, total_obs)


if __name__ == "__main__":
    main()
