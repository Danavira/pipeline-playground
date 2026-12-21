# Beme batch pipeline

This is the current batch pipeline experiment in the repository. It is organized as one self-contained pipeline so it can evolve independently from future batch or streaming experiments.

## Current components

- `generator/` produces synthetic Beme-oriented source records.
- `atlas/` and `contracts/` hold schema and contract material.
- `src/` contains extraction and destination loading code.
- `dbt/` contains warehouse models.
- `dags/` contains orchestration definitions.
- `Dockerfile` and `Dockerfile.generator` define the pipeline and generator images.
- `pyproject.toml` and `uv.lock` define this pipeline's Python environment.

The runtime flow and operational assumptions are still experimental. Consult the code and feature/experiment docs before relying on any behavior as a guarantee. Shared source datasets belong under repository-level `data/`; dataset-specific assets may remain here if they are only used by this pipeline.

## Running

Use this directory as the project root for Python tooling (`cd batch/airflow-dbt`). The required services, environment variables, and local run instructions should be documented here as the pipeline becomes runnable end to end.
