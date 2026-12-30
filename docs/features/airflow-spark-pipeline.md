# Feature: Airflow and Spark pipeline, Postgres to ClickHouse

- **Status:** Ready
- **Owner:** Yasa
- **Created:** 2026-12-30
- **Related experiments/issues:** [Data generator](data-generator.md), [Public demo runner](public-demo-runner.md)

## Problem

The repo has a source database but no pipeline that reads it. This is the first one. It should show how to move a changing transactional database into an analytical one correctly: no lost changes, no duplicates, safe to rerun, and clear about what each run did.

## Goal

A batch pipeline in `batch/airflow-spark/` that copies the five e-commerce tables from PostgreSQL to ClickHouse. It backfills the existing data first, then applies inserts, updates and deletes on a schedule. Along the way it cleans the data, and from the clean tables it builds one wide analytical table (an OBT, "one big table"). Airflow orchestrates and Spark processes.

## Non-goals

- Sub-minute latency. A streaming version (Kafka, Debezium) belongs in `stream/` and can be compared with this one later.
- Exactly-once delivery. The pipeline may process a change twice, but the result must be the same.
- Automatic handling of every schema change. Unsafe ones stop the pipeline.
- A framework shared with other pipelines.
- The public demo frontend. This pipeline only has to avoid blocking it.

## Context and current behavior

- **Source:** the [generator](../../data/generators/ecommerce/README.md) loads `customers`, `products`, `orders`, `order_items` and `payments`. It is one-shot and insert-only, so there are no updates or deletes to capture yet.
- **Platform**, as declared in `data-platform-manifests` on 2026-12-30 (not checked against the live cluster):

| Component | State | Consequence |
|---|---|---|
| Airflow | Helm chart 1.16.0, KubernetesExecutor | Check which Airflow version this runs and whether it is still supported |
| Airflow gitSync | Points to `batch-elt-pipeline`, folder `dags` | Must point to this repo and the pipeline's DAG folder |
| PostgreSQL | One CloudNativePG 17 instance, 512 MiB memory, 10 GiB disk, shared with other apps | A stuck replication slot could fill the disk for all of them |
| ClickHouse | 26.3, one shard, one replica, 10 GiB disk | No replicated engines needed |
| ClickHouse network policy | No rule admits Airflow or Spark | Needs a new ingress rule |
| MinIO | Admits the `airflow` namespace only | Needs a rule if Spark runs in another namespace |
| Spark operator, Kafka | Mentioned in notes, not deployed | The Spark operator has to be added |

## Proposed behavior

### Flow

```text
             backfill: Spark reads tables over JDBC
PostgreSQL ─┤                                        ├─> MinIO (raw) ─> Spark (clean) ─> ClickHouse ─> Spark (OBT) ─> ClickHouse
             incremental: capture task reads the WAL
```

Two DAGs:

- **`ecommerce_backfill`**: started manually, for all tables or a selection.
- **`ecommerce_incremental`**: scheduled, one active run at a time. It refuses to run for a table that hasn't been backfilled.

### Why the WAL and not `updated_at`

| | `updated_at` watermark | WAL (logical decoding) |
|---|---|---|
| Deletes | Invisible: the row is just gone | Captured |
| Several changes between runs | Only the last one is seen | All are seen |
| Late commits | A transaction can set `updated_at`, then commit after the watermark has passed it. That row is lost silently | Changes arrive in commit order |
| Trust | Every writer must set the column. Nothing in our schema enforces it | Postgres records every change itself |
| Source load | Repeated queries that need an index on `updated_at` | Reads the log, not the tables |
| Cost | Simple, stateless for the source | Slot to manage, WAL kept until it is read, no DDL events |

### Backfill and handover

1. Create the publication and the replication slot. Record the slot's starting LSN (the position in the WAL).
2. Read each table in parallel by primary key range, land it in MinIO, then load it with the starting LSN as its version.
3. Incremental runs start from that same LSN. Any change made *during* the backfill is replayed with a higher version, so it wins.

The backfilled tables may mix slightly different moments until the first incremental run passes the end of the backfill. Only then is the table marked `current`.

### Incremental run

1. **Capture:** a small Python task reads the slot without consuming it (`pg_logical_slot_peek_binary_changes`, `pgoutput` format), up to an LSN fixed at the start of the run. It writes the changes to MinIO and records the LSN range.
2. **Advance:** only then does it advance the slot. From here the source can discard that WAL, and later steps retry from MinIO.
3. **Clean:** Spark decodes types, keeps the latest change per key, and applies the cleaning rules.
4. **Check, then load:** the batch is checked in a staging table before it reaches the target.
5. **Build the OBT.**
6. **Reconcile and record.**

A run with no changes still advances the slot. The slot holds back WAL for the whole instance, so other apps' writes pile up behind it too.

If the task dies between recording and advancing, the next capture skips everything up to the recorded LSN.

Spark has no built-in reader for a Postgres replication slot, which is why capture is a separate task. The alternative is Debezium and Kafka: proven, but two always-on services for a scheduled batch job.

### Cleaning

Spark applies typed rules per table: trim text, turn empty strings into nulls, lower-case emails, upper-case currency and country codes.

- **Bad rows** that can't be repaired go to a `quarantine` table with the rule they broke and the run ID. They are never dropped silently.
- **Too many bad rows** (a configurable limit) stops the run, since that points to a broken source or a bug.
- A quarantined update leaves the previous version of that row in ClickHouse, so quarantined keys are reported in the run record.
- The generator's data is already clean, and its schema would reject most bad values. The rules are therefore proven with small hand-written bad rows, and must leave generated data unchanged.

### OBT: `order_lines`

**One row per order item**, with its order, customer, product and payment details.

- **Payments:** an order can have several (failed attempts), so they are summarised per order *before* joining. Joining them directly would duplicate lines.
- **Order amounts:** discount, tax and shipping are split across the lines in proportion to line value, with the rounding remainder on the last line. Summing any amount column then gives the true total. Whole-order totals are not repeated on each line, because summing them would overcount.
- **History:** product name and unit price are as sold, from `order_items`. Customer and category values are current.
- **Contact details:** email and phone are left out.
- **Refresh:** rebuild the whole table each run, then swap it in atomically (`EXCHANGE TABLES`). A change to one customer or product can touch many lines, and a rebuild is always correct. Move to rebuilding only affected orders if measurements on `M` show it is needed.
- **Engine:** plain `MergeTree`, since each rebuild has no duplicates. Ordered by order date first, for time-based queries.

### ClickHouse tables

These apply to the five clean tables.

- **Engine:** `ReplacingMergeTree(_version, _is_deleted)`, `ORDER BY` the source primary key. `_version` is the change's LSN as `UInt64`. Loading the same batch twice gives the same key and version, so retries are safe.
- **Reading:** duplicates remain until ClickHouse merges them. Each table gets a view that uses `FINAL` and hides deleted rows; consumers use the view.
- **Partitions:** none at first. These tables are small, and `ReplacingMergeTree` only deduplicates within a partition.
- **Metadata columns:** `_version`, `_is_deleted`, `_committed_at`, `_run_id`.

### Schema evolution

The decoded WAL has no DDL events, but it describes a table's columns before its changes. Each run compares that with the last known schema.

| Change | Action |
|---|---|
| New column | Add it to ClickHouse as `Nullable`, record it, continue |
| Wider type (`INTEGER` to `BIGINT`) | Alter ClickHouse, record it, continue |
| Dropped column | Keep it in ClickHouse, stop filling it, warn |
| Rename, narrower or incompatible type, primary key change | Stop before loading, with a message saying what changed |

- A rename looks like a drop plus an add, so both in one interval count as a rename and stop the run.
- `ADD COLUMN ... DEFAULT` doesn't log the existing rows as changed. ClickHouse would show `NULL` for them, so that table needs a new backfill.

### Data quality

Checks are tasks in the DAG, so failures are visible and retryable. They run at two points:

| When | Checks | On failure |
|---|---|---|
| Before the load, on the staged batch | Required values, unique key and version, allowed statuses, order total arithmetic | Stop; the target is untouched |
| After the load, on the target | Completeness, aggregates (row counts, `SUM(total_amount)`), orphaned foreign keys, freshness; OBT line count and revenue equal to the clean tables | Mark the run failed and alert |

- **Completeness:** the source keeps moving, so comparing live counts gives false alarms. Incremental runs compare captured changes with loaded plus quarantined ones. A full comparison with the source runs only while nothing is writing to it.
- **Freshness:** measured from the WAL commit time. The generator's `created_at` values stop at 2026-01-01, so they can't be used.

### Configuration

- **Settings** (hosts, credentials, bucket, limits): one typed `pydantic-settings` module, filled from environment variables. Missing values fail at startup.
- **Schedule:** a setting like the others, so changing it needs no code change.
- **Tables** (key, columns, type mapping, checks): typed definitions in version control. DAGs are built from these, so adding a table doesn't mean writing another DAG.

### Code quality

The old pipeline's main problem was code quality, so this is a requirement and not a preference:

- **Thin DAGs:** they only order tasks. Logic lives in an importable package.
- **Transformations are pure functions** from DataFrame to DataFrame, separate from reading and writing.
- **One definition per thing:** no table, column list or setting is declared twice within the pipeline.
- **Typed throughout**, with `ruff` and a type checker in CI.
- **Unit tests** for cleaning rules, OBT arithmetic, WAL decoding and schema comparison.
- **Small pull requests**, one milestone each.

### Run records

Kept in a separate `pipeline_control` PostgreSQL database, never in the source:

- `runs`: DAG run, type, status, start and end, code version, error
- `table_runs`: LSN range, rows read, loaded, deleted and quarantined, duration
- `check_results`: check, expected, observed, result
- `table_state`: backfill status, last captured and last loaded LSN
- `schema_versions`: columns seen and when

This is also the source of truth for progress, so it needs transactions. That is why it isn't in ClickHouse.

### Failure behavior

- Any task can be retried, and any run repeated from MinIO, without changing the final result.
- A lost or invalidated slot means changes may be missing. The pipeline stops and asks for a backfill; it never quietly creates a new slot.
- `TRUNCATE` on a source table stops the pipeline.
- An update that leaves a large text value unchanged may omit that value from the WAL. The pipeline must detect this and never write it as empty.

## Constraints and assumptions

- **Data/source constraints:** the pipeline needs a role with `REPLICATION`, and ownership of the tables or an existing publication. It doesn't change source tables.
- **Runtime/deployment constraints:** runs locally with Docker Compose first, then on Kubernetes through ArgoCD, with Spark jobs as `SparkApplication` resources. Images need explicit tags from a registry the Kyverno policy allows.
- **Correctness, replay, or idempotency needs:** at-least-once processing with an idempotent result.
- **Security or privacy constraints:** credentials come from environment variables, or ExternalSecrets on the platform. Pipeline roles get only the access they need.
- **Shared Postgres instance:** the source and `pipeline_control` are separate databases on the existing instance, each with its own role.
- **WAL safety:** because the instance is shared, `max_slot_wal_keep_size` must be set before the first slot is created. A stalled pipeline then loses its slot (and needs a backfill) and doesn't fill the disk for the other apps. Alert on slot lag well before that, and drop the slot if the pipeline is paused for long.
- **Demo runs:** schema, slot, bucket prefix and ClickHouse database names must be parameters, so runs can be isolated and removed later.
- **Assumptions to validate:**
  - A change's LSN always increases for a given row, including several updates in one transaction.
  - The capture task can handle a large transaction in limited memory. Postgres returns whole transactions, so batch size has a floor.
  - The ClickHouse Spark connector supports the chosen Spark version and ClickHouse 26.3. If not, use JDBC.
  - The compute node has room for a Spark driver and executor.

## Acceptance criteria

- [ ] After a backfill of size `S`, every ClickHouse view matches its source table in row count and row-level checksum.
- [ ] Changes made while a backfill runs are present and correct after the next incremental run.
- [ ] Inserts, updates and deletes all reach ClickHouse, including several changes to one row in one transaction.
- [ ] Running any batch twice leaves the views unchanged.
- [ ] Killing the run at each step, then retrying, loses and duplicates nothing.
- [ ] A new nullable column appears in ClickHouse without manual work. A rename stops the run before the load.
- [ ] A repairable bad row is cleaned, an unrepairable one is quarantined with its reason, and a batch over the limit is stopped before it reaches the target.
- [ ] Cleaning leaves generated data unchanged.
- [ ] `order_lines` has one row per order item, and its summed amounts equal the order totals to the cent.
- [ ] A changed customer or product is reflected on all its lines after the next run.
- [ ] Linting, type checks and unit tests pass in CI.
- [ ] A lost slot stops the pipeline with a message that says how to recover.
- [ ] Every run, including failed ones, has its LSN range, row counts, check results and duration recorded.
- [ ] The README covers local setup, both DAGs, configuration and recovery.
- [ ] Size `M` backfill time and resource use are recorded in `docs/experiments/`.

## Experiment plan (if applicable)

Not an experiment in itself, but it is the baseline for later ones. The first record should measure a size `M` backfill and an incremental run. A useful follow-up is the same workload through Debezium and Kafka.

## Risks and tradeoffs

- **Spark is more than this data needs.** Size `M` is about 4.5 million rows, which plain Python or ClickHouse's own `postgresql()` function could move. Spark is here to practise a pattern that scales; the README should say so.
- **Own WAL decoding:** less infrastructure than Debezium, but we own the parser and its edge cases. If it grows beyond a small module, switch to Debezium.
- **Shared Postgres:** decoding, slots and backfill reads affect every app on the instance. Accepted because the load is small; the WAL limit above is the safeguard, and backfill parallelism should stay low.
- **Full OBT rebuild:** repeats work every run in exchange for simplicity.
- **`FINAL` costs query time.** Fine at this size; measure it on `M`.

## Open questions

Decided 2026-12-30:

- **Capture method:** a Python task reads the slot and lands changes in MinIO. Move to Debezium if the decoder outgrows a small module.
- **Source location:** the existing shared PostgreSQL instance. The load is small.
- **Transformations:** cleaning rules, then an OBT.
- **Schedule:** a setting, chosen at deployment.
- **Lesson from the old pipeline:** code quality, see above.

Still open:

- **Versions:** Airflow, Spark and the ClickHouse connector, chosen together at the start of milestone 1.

## Implementation notes

Suggested milestones, each its own branch and pull request:

1. Local environment, settings, run records and CI.
2. Backfill of one table (`customers`) end to end, including cleaning, then all five.
3. Data quality checks and quarantine.
4. The `order_lines` OBT.
5. Generator change mode: seeded inserts, updates and deletes. **Incremental work can't be tested without it.** Update the [generator brief](data-generator.md) first.
6. WAL capture and incremental loads, including the handover from backfill.
7. Schema evolution.
8. Kubernetes: Spark operator, network policies, gitSync, secrets, slot monitoring.
