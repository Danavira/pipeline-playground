# airflow-dbt batch pipeline

This is the current batch pipeline experiment in the repository. It is organized as one self-contained pipeline so it can evolve independently from future batch or streaming experiments.

## Current components

- `src/` contains extraction and destination loading code.
- `dbt/` contains warehouse models.
- `dags/` contains orchestration definitions.
- `Dockerfile` defines the pipeline image.
- `pyproject.toml` and `uv.lock` define this pipeline's Python environment.

The runtime flow and operational assumptions are still experimental. Consult the code and feature/experiment docs before relying on any behavior as a guarantee. Shared source datasets belong under repository-level `data/`; dataset-specific assets may remain here if they are only used by this pipeline.

## Source data

This pipeline reads from a source PostgreSQL database that it does not own. The synthetic data generator for that database is being rebuilt as a standalone project under `data/generators/`; it is not part of this pipeline.

Known gap: `src/batch_elt/extract/pg_extractor.py` reads and updates a `_elt_watermarks` table in the source database, which the old generator used to create. Watermarks are pipeline state and should move into storage this pipeline owns.

## Running

Use this directory as the project root for Python tooling (`cd batch/airflow-dbt`). The required services, environment variables, and local run instructions should be documented here as the pipeline becomes runnable end to end.
