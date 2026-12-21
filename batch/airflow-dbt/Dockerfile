# ELT job image — used by bronze, silver, and gold KubernetesPodOperator tasks.
FROM python:3.12-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY batch/airflow-dbt/pyproject.toml batch/airflow-dbt/uv.lock batch/airflow-dbt/README.md ./
RUN uv sync --frozen --no-dev

COPY batch/airflow-dbt/src/ ./src/
COPY batch/airflow-dbt/dbt/ ./dbt/

ENV PYTHONPATH=/app/src \
    PATH="/app/.venv/bin:$PATH"

# Default entrypoint is overridden per-task in the DAG.
CMD ["python", "-m", "batch_elt.extract.pg_extractor"]
