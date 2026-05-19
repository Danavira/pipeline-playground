# Batch ELT Pipeline on Kubernetes

A medallion ELT pipeline built on Kubernetes, ingesting BIS Locational Banking Statistics data from PostgreSQL through MinIO into ClickHouse, orchestrated by Airflow and transformed by dbt.

```
BIS CSV → Generator → PostgreSQL → MinIO (bronze) → ClickHouse (silver) → ClickHouse (gold)
```

## Stack

| Layer | Tool |
|---|---|
| Source database | PostgreSQL |
| Object storage (bronze) | MinIO |
| Warehouse (silver / gold) | ClickHouse |
| Transformation | dbt-clickhouse |
| Schema management | Atlas HCL |
| Orchestration | Airflow — `KubernetesPodOperator` |
| Python runtime | uv, Python 3.12 |

## Repository Structure

```
batch-elt-pipeline/
├── atlas/                  # PostgreSQL schema (Atlas HCL)
├── contracts/              # Data contracts (schema, rules, guarantees)
├── dags/                   # Airflow DAGs
├── dbt/
│   └── models/
│       ├── silver/         # stg_bis_series, stg_bis_observations
│       └── gold/           # bis_cross_border_claims, bis_country_exposure
├── generator/              # BIS CSV → PostgreSQL streamer
├── src/batch_elt/
│   ├── config/             # Settings dataclasses, schema definitions
│   ├── extract/            # Bronze: PostgreSQL → MinIO
│   ├── load/               # Silver: MinIO → ClickHouse
│   └── utils/              # Shared utilities (retry, logging)
└── tests/
```

## Data

**Source:** BIS Locational Banking Statistics (`WS_LBS_D_PUB_csv_col.csv`)
- 608,570 series rows × 193 quarterly periods (1977-Q4 → 2025-Q4)
- ~49M non-null observations after melting wide format to long

The source CSV is not committed. It is loaded onto a Kubernetes PersistentVolumeClaim and mounted to the generator pod at `/data/`.

## Data Flow

### Generator

Streams the BIS CSV row by row, inserting one series per second into PostgreSQL to simulate live ingestion. Each series upserts its observations in a single transaction. PostgreSQL schema is managed by Atlas (`atlas/schema.hcl`).

Tables written:
- `bis_series` — one row per series key (608,570 rows)
- `bis_observations` — one row per series/period pair (~49M rows)
- `_elt_watermarks` — watermark state for incremental extraction

### Bronze — PostgreSQL → MinIO

`pg_extractor.py` reads from PostgreSQL using an incremental watermark on `updated_at`, writes batches as Parquet to MinIO under `{table}/dt={date}/run_id={uuid}/part-{n}.parquet`, and updates the watermark on success. Safe to replay.

### Silver — MinIO → ClickHouse

`clickhouse_loader.py` lists all Parquet objects in MinIO, skips paths already recorded in `bis_raw._elt_file_loads`, and inserts new files into ClickHouse `ReplacingMergeTree` tables. Idempotent on re-run.

### Gold — ClickHouse → ClickHouse

dbt runs against ClickHouse producing two analytical models:

| Model | Description |
|---|---|
| `bis_cross_border_claims` | Quarterly claims aggregated by reporting country, counterparty, currency, and instrument |
| `bis_country_exposure` | Net cross-border exposure per country pair per quarter (`claims - liabilities`) |

## Orchestration

Airflow DAG `bis_elt` runs daily at **02:00 Asia/Jakarta**. Three tasks in sequence, each isolated as a `KubernetesPodOperator`:

```
bronze_extract → silver_load → gold_transform
```

Non-secret configuration is injected via a Kubernetes ConfigMap. Credentials are injected via a Kubernetes Secret.

## Configuration

All configuration is read from environment variables. No hard-coded values.

| Variable | Description |
|---|---|
| `PG_HOST`, `PG_PORT`, `PG_DBNAME`, `PG_USER`, `PG_PASSWORD` | PostgreSQL |
| `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, `MINIO_BUCKET` | MinIO |
| `CLICKHOUSE_HOST`, `CLICKHOUSE_PORT`, `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD`, `CLICKHOUSE_DATABASE` | ClickHouse |
| `DATA_CSV_PATH` | Path to BIS CSV inside the pod (default: `/data/WS_LBS_D_PUB_csv_col.csv`) |
| `SLEEP_INTERVAL` | Generator insert interval in seconds (default: `1.0`) |

## Images

| Image | Purpose |
|---|---|
| `Dockerfile` | ELT job image — used by all three Airflow tasks. Built with uv, includes `src/` and `dbt/`. |
| `Dockerfile.generator` | Generator image — lighter, pip-managed, includes only the generator and its dependencies. |

## Key Design Decisions

- **ELT not ETL.** Raw data lands in MinIO and ClickHouse before any transformation. All transformation logic lives in dbt SQL.
- **No Spark.** Pure Python with polars for Parquet I/O. Simpler to deploy, easier to test, and sufficient for this dataset size and ingestion rate.
- **Incremental watermark.** The extractor tracks `updated_at` in a dedicated PostgreSQL table. Replayable without full reloads.
- **File-path deduplication.** The silver loader tracks loaded MinIO paths in ClickHouse. Re-running a load skips already-processed files without double-counting.
- **`ReplacingMergeTree`.** ClickHouse engine choice for series tables — handles re-ingested rows without table locks.
- **Atlas for PostgreSQL schema.** Declarative HCL with drift detection. ClickHouse schema is owned by dbt.
- **`KubernetesPodOperator` per stage.** Each pipeline layer runs as an isolated pod — independent retries, scaling, and log collection.
