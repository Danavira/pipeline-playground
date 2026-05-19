import os
import pendulum
from datetime import timedelta

from airflow import DAG
from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
from kubernetes.client import models as k8s


"""
BIS Locational Banking Statistics — medallion ELT DAG.

Flow:
  bronze_extract   → PostgreSQL → MinIO (Parquet, incremental watermark)
  silver_load      → MinIO → ClickHouse (raw tables, file-dedup tracking)
  gold_transform   → ClickHouse → ClickHouse (dbt models)

Each step runs as an isolated KubernetesPodOperator so it can be scaled,
retried, and observed independently.
"""


NAMESPACE       = os.getenv("NAMESPACE", "data-platform")
ELT_IMAGE       = os.getenv("ELT_IMAGE")
CONFIGMAP_NAME  = os.getenv("CONFIGMAP_NAME")
SECRET_NAME     = os.getenv("SECRET_NAME")
IMAGE_PULL_SECRET = os.getenv("IMAGE_PULL_SECRET")
EMAIL           = os.getenv("EMAIL")

tz = pendulum.timezone("Asia/Jakarta")

default_args = {
    "owner": "airflow",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email": [EMAIL] if EMAIL else [],
    "email_on_failure": bool(EMAIL),
}

_env_from = [
    k8s.V1EnvFromSource(
        config_map_ref=k8s.V1ConfigMapEnvSource(name=CONFIGMAP_NAME)
    ),
    k8s.V1EnvFromSource(
        secret_ref=k8s.V1SecretEnvSource(name=SECRET_NAME)
    ),
]

_pull_secrets = [{"name": IMAGE_PULL_SECRET}] if IMAGE_PULL_SECRET else []

_pod_labels = {"app": "bis-elt"}

_node_selector = {"role": "compute"}
_tolerations = [
    k8s.V1Toleration(key="role", value="compute", effect="NoSchedule")
]

with DAG(
    dag_id="bis_elt",
    schedule="0 2 * * *",  # daily at 02:00 local time
    start_date=pendulum.datetime(2026, 5, 18, 2, 0, tz=tz),
    catchup=False,
    is_paused_upon_creation=False,
    default_args=default_args,
    tags=["bis", "elt", "medallion"],
) as dag:

    bronze_extract = KubernetesPodOperator(
        task_id="bronze_extract",
        name="bis-elt-bronze",
        namespace=NAMESPACE,
        image=ELT_IMAGE,
        image_pull_secrets=_pull_secrets,
        cmds=["python", "-m", "batch_elt.extract.pg_extractor"],
        env_from=_env_from,
        labels=_pod_labels,
        node_selector=_node_selector,
        tolerations=_tolerations,
        in_cluster=True,
        get_logs=True,
        log_events_on_failure=True,
        is_delete_operator_pod=True,
    )

    silver_load = KubernetesPodOperator(
        task_id="silver_load",
        name="bis-elt-silver",
        namespace=NAMESPACE,
        image=ELT_IMAGE,
        image_pull_secrets=_pull_secrets,
        cmds=["python", "-m", "batch_elt.load.clickhouse_loader"],
        env_from=_env_from,
        labels=_pod_labels,
        node_selector=_node_selector,
        tolerations=_tolerations,
        in_cluster=True,
        get_logs=True,
        log_events_on_failure=True,
        is_delete_operator_pod=True,
    )

    gold_transform = KubernetesPodOperator(
        task_id="gold_transform",
        name="bis-elt-gold",
        namespace=NAMESPACE,
        image=ELT_IMAGE,
        image_pull_secrets=_pull_secrets,
        cmds=[
            "dbt", "run",
            "--project-dir", "/app/dbt",
            "--profiles-dir", "/app/dbt",
        ],
        env_from=_env_from,
        labels=_pod_labels,
        node_selector=_node_selector,
        tolerations=_tolerations,
        in_cluster=True,
        get_logs=True,
        log_events_on_failure=True,
        is_delete_operator_pod=True,
    )

    bronze_extract >> silver_load >> gold_transform
