# Architecture and comparison guide

## Current code shape

The current Beme batch pipeline under `batch/airflow-dbt/` suggests a path from generated/source data through PostgreSQL, extraction and loading code, ClickHouse, dbt models, and Airflow orchestration. These components are useful context for experiments, but they are not mandatory boundaries. Verify details in code before relying on this summary.

## Repository ownership boundaries

- `data/` contains shared datasets and reusable data creation assets. Large or private files may be ignored; document how to obtain them.
- `batch/<stack-name>/` contains one batch pipeline named for its tool stack and owns its runtime code, dependencies, tests, and deployment configuration.
- `stream/<stack-name>/` follows the same ownership rule for one streaming pipeline.
- `docs/` contains repository-wide feature briefs, experiment records, and architecture guidance.
- `.github/` contains automation that applies across pipeline directories; pipeline-specific automation should be scoped clearly.

Avoid a large shared application framework early. If multiple pipelines need the same code, record the duplication and extract a shared package only when the common interface and ownership are clear.

## Possible pipeline boundaries

An experiment can use some or all of these stages:

1. **Source** — a database, API, file, event stream, or generated fixture.
2. **Extract** — query, pagination, CDC, snapshot, or file read.
3. **Land** — raw files or tables, with a defined replay and metadata strategy.
4. **Load** — append, upsert, merge, replace, or bulk ingestion into a destination.
5. **Transform** — SQL, dbt, Python, or another execution engine.
6. **Orchestrate** — a script, scheduler, workflow engine, or managed service.
7. **Observe** — logs, metrics, counts, lineage, and failure reporting.

An experiment may intentionally collapse or omit stages. State what it does so comparisons remain fair.

## Comparison dimensions

Choose dimensions relevant to the question. Common ones include:

| Dimension | Questions to capture |
|---|---|
| Correctness | Are records lost, duplicated, reordered, or transformed unexpectedly? |
| Replay and recovery | Can a run be repeated or resumed safely after partial failure? |
| Throughput and latency | What volume and duration were observed, under what conditions? |
| Resource use and cost | What compute, memory, storage, and service costs were observed or estimated? |
| Complexity | How much code, configuration, and operational knowledge does it require? |
| Operations | How are retries, backfills, schema changes, and failures handled? |
| Portability | How tied is the approach to a specific engine, provider, or runtime? |
| Developer experience | How easy is it to develop, debug, and reproduce locally? |

Do not compare raw performance numbers without recording dataset size, hardware or service tier, concurrency, versions, and relevant configuration. Mark estimates separately from measurements.

## Architecture decision notes

There is no default winner. When an experiment informs a choice, record the question and evidence in `docs/experiments/`. If a decision becomes a project direction, summarize its scope, rationale, and revisit conditions in the relevant feature brief or a dated decision note under `docs/experiments/`.
