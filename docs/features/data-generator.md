# Feature: Data generator

- **Status:** Draft
- **Owner:** Yasa
- **Created:** 2026-12-24
- **Related experiments/issues:** [Public demo runner](public-demo-runner.md)

## Problem

Pipelines in this repo need a source system to extract from. The previous generator lived inside `batch/airflow-dbt/`. Its schema was defined three times (raw DDL strings, Atlas HCL, and unused dataclasses), it was tied to the old "beme" domain, and its output was not reproducible because it used the global `random` module and `datetime.now()`. The old generator was removed in `97c0925`, so the pipelines currently have no source data. The external dataset that used to sit in `data/` was also deleted; all data is now generated.

## Goal

A standalone generator that inserts fake data into a PostgreSQL source database with a fixed schema. It stands in for "the application" that owns that database. Every pipeline, batch or stream, reads from that database the way it would read from a real external system.

## Non-goals

- Pipeline logic of any kind: extraction, watermarks, loading, or transformation.
- Pipeline state in the source database. `_elt_watermarks` belongs to the pipelines, not here.
- Schema evolution or a migration tool, while the schema stays fixed.
- An ORM or object-mapping layer. Rows are append-only inserts, so an ORM adds a layer without paying for it.
- Use of real or external datasets.
- Realistic update and delete behaviour, for now (see Open questions).

## Context and current behavior

- No generator exists in the tree. The previous one can be seen in git history before `97c0925`, as a reference only.
- `batch/airflow-dbt` still expects the old tables (`users`, `personas`, `generated_tasks`, `user_activity`) through its extractor and dbt silver models. It also still expects a `_elt_watermarks` table in the source database. See [its README](../../batch/airflow-dbt/README.md).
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
│   └── load.py         # COPY rows into Postgres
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
- `--dsn` or environment variables for the connection
- `--target-schema`: optional; lets demo runs write into a schema scoped to a `run_id`

The command creates the schema if it's missing, generates rows in dependency order (parent tables first), loads them with `COPY`, and prints row counts per table.

### Reproducibility rules

- Each generator gets its own `random.Random(seed)` instance. Faker or mimesis libraries are seeded the same way, and the global `random` module is never used.
- Timestamps are offsets from a fixed reference time, never from `now()`.
- IDs are derived from the seeded RNG (for example, a seeded UUID), never from `uuid4()`.
- Foreign keys point only at rows already generated in the same run.

### Failure behavior

- If loading any table fails, the whole run is rolled back (one transaction), or the target schema is dropped. No partial dataset is left behind.
- Exit code: non-zero on failure.

## Constraints and assumptions

- **Data/source constraints:** synthetic data only. No real people, organizations, or private data.
- **Runtime/deployment constraints:** runs locally against a Postgres container, and on the platform as a Kubernetes Job (the platform runs Postgres through CloudNativePG). The image is built by its own CI job.
- **Correctness, replay, or idempotency needs:** the same seed and size must produce identical rows. Running twice into the same target must either fail clearly or replace the data, never duplicate it.
- **Security or privacy constraints:** no credentials in the repo. The DSN comes from environment variables, or from an ExternalSecret on the platform.
- **Assumptions to validate:**
  - `COPY` speed is good enough for the `M` preset within the demo run timeout.
  - A fixed schema is enough for the first pipeline comparisons.

## Acceptance criteria

- [ ] `schema.sql` is the only definition of the source schema in the repo.
- [ ] Running the generator twice with the same `--seed` and `--size` into empty databases produces identical table contents (compared by row-level checksum).
- [ ] Different seeds produce different data.
- [ ] Row counts per table match the size preset and are printed at the end.
- [ ] All foreign keys are valid after loading.
- [ ] A failed load leaves no partial data in the target.
- [ ] `--target-schema` writes only into that schema.
- [ ] The README documents setup, commands, presets, and the schema.
- [ ] No code under `batch/` or `stream/` imports the generator.

## Experiment plan (if applicable)

Not an experiment in itself. It supplies the fixed, seeded input that makes pipeline comparisons fair. Experiment records should cite the generator version, seed, and size preset they used.

## Risks and tradeoffs

- **Plain SQL plus hand-written generators:** column changes must be made in both `schema.sql` and the matching generator. This is acceptable while the schema is fixed. Consider SQLAlchemy Core if the two start drifting apart.
- **Append-only data limits experiments:** change-data-capture (CDC) and incremental-load experiments need updates and deletes. That is deferred, but the base class should not rule it out.
- **Breaking change for `batch/airflow-dbt`:** a new domain means its extractor and dbt models must be updated. Track that as a separate unit of work.

## Open questions

- **Domain and tables:** what does the source app model? It should have a few related tables, timestamps (`created_at`, `updated_at`), and enough variety for joins and aggregations in dbt.
- **Name:** what is `<name>` for the directory and package?
- **Run mode:** one-shot batch only, or also a continuous mode that trickles in inserts and updates for streaming and CDC experiments later?
- **Size presets:** how many rows for `S` and `M`?
- **Fake data library:** Faker, mimesis, or hand-rolled value lists?
- **Applying the schema:** done by the generator itself, or as a separate step (psql, or an init Job)?

## Implementation notes

Suggested order:

1. Decide the domain, then write `schema.sql`.
2. Write the base generator class: seeded RNG, reference time, `rows()` interface.
3. Write one generator per table, parent tables first.
4. Load with `COPY` inside a transaction, then report counts.
5. Add the CLI, Dockerfile, and README.
6. Add CI: lint plus an image build for the generator.
7. Separate unit of work: point `batch/airflow-dbt` at the new schema and move watermarks out of the source database.
