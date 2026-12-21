# Batch pipelines

Create one directory per batch pipeline, named for its technology stack. Use a single tool name when it defines the pipeline (for example, `airflow/`) and combine tool names when the pipeline depends on a hybrid stack (for example, `airflow-spark/`). Keep the directory self-contained so each stack can evolve without making its choices repository-wide defaults.

Suggested contents:

```text
batch/<stack-name>/
├── README.md             # purpose, run instructions, current state
├── pyproject.toml         # dependencies and tool config, when Python is used
├── src/                   # pipeline-specific packages
├── tests/                 # pipeline-specific tests
├── dbt/                   # models and profiles, when used
├── dags/                  # orchestration definitions, when used
├── infra/                 # deployment/config manifests, when used
├── Dockerfile             # optional pipeline image
└── experiments/           # only if tightly coupled; otherwise use docs/experiments
```

Keep only relevant directories; this is a guide, not a required scaffold. Store shared source datasets and reusable data creation tools under the root `data/` when they serve multiple experiments. Pipeline-specific fixtures and scripts may live with the pipeline. Document shared-data references and expected paths in the pipeline README.

## Current pipeline

- [Airflow and dbt pipeline](airflow-dbt/README.md)
