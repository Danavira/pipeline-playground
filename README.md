# ELT Pipeline Experiments

This repository is a workspace for trying and comparing ELT pipeline designs. The code currently in the repo is a starting point and may be changed or discarded as experiments evolve.

The goal is to keep the reasoning and results alongside the code: what was tried, under what conditions, what happened, and what the result does and does not tell us.

## Start here

- [Project overview](docs/overview.md)
- [Architecture and comparison dimensions](docs/architecture.md)
- [Experiment log](docs/experiments/README.md)
- [Feature briefs](docs/features/README.md)
- [Feature brief template](docs/features/FEATURE_TEMPLATE.md)
- [Agent instructions](CLAUDE.md)

## Current workspace snapshot

The current tree includes a Beme batch pipeline under `batch/airflow-dbt/`, with a Python generator, PostgreSQL-oriented schema and extraction code, a ClickHouse loader, dbt models, and an Airflow DAG. This describes the present code only; it is not a commitment to those tools or to a single canonical pipeline. See the docs for how to capture alternatives and results.

## Repository layout

```text
pipeline-playground/
├── data/                 # shared datasets and reusable data creation assets
├── batch/                # one directory per batch pipeline
│   └── airflow-dbt/      # Airflow and dbt stack for the Beme batch pipeline
├── stream/               # one directory per streaming pipeline
├── docs/                 # shared architecture, feature briefs, experiment records
└── .github/              # repository-level automation
```

Each pipeline owns its code, dependencies, tests, and deployment configuration. See [batch pipeline layout](batch/README.md) and [stream pipeline layout](stream/README.md) for suggested contents. Keep shared data under `data/`; keep pipeline-specific fixtures alongside that pipeline.

## Proposing work

Create a feature brief from `docs/features/FEATURE_TEMPLATE.md` before implementing a feature. Use a short, descriptive filename such as `incremental-file-load.md`. Agents should read the brief and relevant overview, architecture, and experiment records before planning.

## Recording an experiment

Add an entry or a dedicated file under `docs/experiments/`. Capture the question, exact setup and inputs, method, observations, conclusion, limitations, and follow-up. Label planned or unrun work clearly; do not present expected results as measured results.
