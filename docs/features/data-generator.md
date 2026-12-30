# Feature: Data generator

- **Status:** In progress (generator works; Dockerfile and CI image build remain)
- **Owner:** Yasa
- **Created:** 2026-12-24
- **Related experiments/issues:** [Public demo runner](public-demo-runner.md)

## Problem

Pipelines in this repo need a source system to extract from. The previous generator lived inside the now-removed `batch/airflow-dbt/` pipeline. Its schema was defined three times (raw DDL strings, Atlas HCL, and unused dataclasses), it was tied to the old "beme" domain, and its output was not reproducible because it used the global `random` module and `datetime.now()`. The old generator was removed in `97c0925`, so the pipelines currently have no source data. The external dataset that used to sit in `data/` was also deleted; all data is now generated.

## Goal

A standalone generator that inserts fake data into a PostgreSQL source database with a fixed schema. It stands in for "the application" that owns that database. Every pipeline, batch or stream, reads from that database the way it would read from a real external system.

## Non-goals

- Pipeline logic of any kind: extraction, watermarks, loading, or transformation.
- Pipeline state in the source database. `_elt_watermarks` belongs to the pipelines, not here.
- Schema evolution or a migration tool, while the schema stays fixed.
- An ORM or object-mapping layer. Rows are append-only inserts, so an ORM adds a layer without paying for it.
- Use of real or external datasets.
- Realistic update and delete behaviour, for now. Continuous mode will add it, and it matters more because extraction is WAL-based.

## Context and current behavior

- The generator is in `data/generators/ecommerce/`. The previous one can be seen in git history before `97c0925`, as a reference only.
- No pipelines exist yet (the earlier `batch/airflow-dbt` pipeline was removed in `db5610b`), so no consumer constrains the schema.
- `data/README.md` and `.gitignore` already allow versioned generators under `data/generators/`.

## Proposed behavior

### Location and layout

A self-contained project under `data/generators/<name>/`, with its own `pyproject.toml`, image, and README. Pipelines never import its code.

```text
data/generators/<name>/
├── schema.sql          # single source of truth for the source schema
├── src/<package>/
│   ├── base.py         # base generator class: seeded RNG, fixed reference time
│   ├── <table>.py      # one generator subclass per table
│   ├── dataset.py      # size presets, table order, batching
│   ├── load.py         # COPY rows into Postgres
│   └── cli.py          # command line
├── pyproject.toml
├── Dockerfile
└── README.md
```

### Design decisions

| Decision | Choice | Reason |
|---|---|---|
| Schema definition | Plain SQL DDL in `schema.sql`, applied with `psql` | The schema is in Postgres's own language, with one definition and nothing lost in translation. Atlas can be pointed at it later if needed. |
| Row generation | Plain Python OOP: a base generator class plus one subclass per table, yielding dataclasses or tuples | Simple and typed, and you can build it by hand |
| Database access | psycopg 3 | Already used in the repo |
| Loading | Postgres `COPY` | Fast and simple. Inserting one row at a time does not scale to the larger presets. |
| ORM / dbt / Pydantic | Not used | ORM: append-only inserts don't benefit. dbt transforms warehouse data and doesn't define sources or generate rows. Pydantic: the generator controls the values, so there's little to validate. |

### Interface

The command line takes:

- `--seed`: required for reproducible runs
- `--size`: a preset such as `S` or `M`
- `--dsn`, or `SOURCE_DSN` or the `PG*` environment variables for the connection
- `--target-schema`: optional; lets demo runs write into a schema scoped to a `run_id`

The command creates the schema if it's missing, generates rows in dependency order (parent tables first), loads them with `COPY`, and prints row counts per table.

### Reproducibility rules

- Each generator gets its own `random.Random` instance, seeded with the run's seed plus the table name. Faker or mimesis libraries are seeded the same way, and the global `random` module is never used.
- Timestamps are offsets from a fixed reference time, never from `now()`.
- IDs are sequential integers assigned by the generator, never by the database or `uuid4()`.
- Foreign keys point only at rows already generated in the same run.

### Failure behavior

- If loading any table fails, the whole run is rolled back (one transaction), or the target schema is dropped. No partial dataset is left behind.
- Exit code: non-zero on failure.

## Constraints and assumptions

- **Data/source constraints:** synthetic data only. No real people, organizations, or private data.
- **Runtime/deployment constraints:** runs locally against a Postgres container, and on the platform as a Kubernetes Job (the platform runs Postgres through CloudNativePG). The image is built by its own CI job.
- **Correctness, replay, or idempotency needs:** the same seed and size must produce identical rows. Running twice into the same target must either fail clearly or replace the data, never duplicate it.
- **Security or privacy constraints:** no credentials in the repo. The DSN comes from environment variables, or from an ExternalSecret on the platform.
- **WAL-based extraction:** the generator only writes ordinary SQL, but the source must suit logical decoding:
  - Postgres runs with `wal_level = logical`, both locally and on CloudNativePG.
  - Every table has a primary key, so updates and deletes can be identified. `REPLICA IDENTITY FULL` (old row values on update and delete) is a choice for the pipeline to request, not a generator default.
  - Tables are never `UNLOGGED`. `COPY` is WAL-logged as normal.
  - Publications and replication slots belong to the pipelines, not the generator. A slot sees only changes made after it is created, so a pipeline either creates its slot before the generator runs or takes an initial snapshot.
- **Assumptions to validate:**
  - `COPY` speed is good enough for the `M` preset within the demo run timeout. Observed 2026-12-30: `M` took 84 s and about 150 MB of memory on a local machine with Postgres 17 in Docker; not yet measured on the platform.
  - A fixed schema is enough for the first pipeline comparisons.

## Acceptance criteria

- [x] `schema.sql` is the only definition of the source schema in the repo.
- [x] Running the generator twice with the same `--seed` and `--size` into empty databases produces identical table contents (compared by row-level checksum).
- [x] Different seeds produce different data.
- [x] Row counts per table match the size preset and are printed at the end.
- [x] All foreign keys are valid after loading.
- [x] A failed load leaves no partial data in the target.
- [x] `--target-schema` writes only into that schema.
- [x] The README documents setup, commands, presets, and the schema.
- [x] No code under `batch/` or `stream/` imports the generator.

## Experiment plan (if applicable)

Not an experiment in itself. It supplies the fixed, seeded input that makes pipeline comparisons fair. Experiment records should cite the generator version, seed, and size preset they used.

## Risks and tradeoffs

- **Plain SQL plus hand-written generators:** column changes must be made in both `schema.sql` and the matching generator. This is acceptable while the schema is fixed. Consider SQLAlchemy Core if the two start drifting apart.
- **Append-only data limits experiments:** change-data-capture (CDC) and incremental-load experiments need updates and deletes. That is deferred, but the base class should not rule it out.

## Open questions

Decided 2026-12-24:

- **Domain:** e-commerce. Tables are `customers`, `products`, `orders`, `order_items`, and `payments`. Keep it simple: the project is about pipelines, not data modelling.
- **Run mode:** one-shot first. A continuous mode (trickled inserts and updates) comes later, and the base class should leave room for it.
- **Size presets (starting point, tune after measuring):** `S` is about 1k customers and 10k orders. `M` is about 100k customers and 1M orders.
- **Fake data library:** Faker, seeded through the run's seed.
- **Name and layout:** `data/generators/ecommerce/`, package `ecommerce_generator`. A single domain; multiple domains are not planned.
- **Applying the schema:** the generator applies `schema.sql` itself, behind a `--create-schema` flag that is on by default. Alembic is deferred until a schema evolution experiment needs it; at that point `schema.sql` becomes the baseline migration.
- **Incremental extraction:** pipelines read changes from the Postgres WAL (logical decoding), not from `updated_at` watermarks. See "WAL-based extraction" under Constraints.

Decided 2026-12-30:

- **Exact table list and columns:** defined in `data/generators/ecommerce/schema.sql`. IDs and timestamps have no database defaults, so a value the generator forgets fails the load instead of breaking reproducibility.

## Implementation notes

Suggested order:

1. Decide the domain, then write `schema.sql`.
2. Write the base generator class: seeded RNG, reference time, `rows()` interface.
3. Write one generator per table, parent tables first.
4. Load with `COPY` inside a transaction, then report counts.
5. Add the CLI, Dockerfile, and README.
6. Add CI: lint plus an image build for the generator.
