from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago

from scripts.clickhouse_http import execute, query

DATASET_PATH = "/opt/airflow/data/generated/rag_documents.jsonl"


def run_cmd(command: list[str], env: dict | None = None) -> None:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    print("Running:", " ".join(command))
    subprocess.run(command, check=True, env=merged_env)


def generate_rag_documents() -> None:
    run_cmd([
        "python",
        "/opt/airflow/data_generator/generate_documents.py",
        "--project-root",
        "/opt/airflow",
        "--output",
        DATASET_PATH,
        "--analysis-output",
        "/opt/airflow/output",
    ])


def validate_documents() -> None:
    path = Path(DATASET_PATH)
    if not path.exists():
        raise FileNotFoundError(path)
    count = 0
    required = {"doc_id", "source_type", "source_path", "title", "language", "content", "created_at"}
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            count += 1
            item = json.loads(line)
            missing = required - set(item)
            if missing:
                raise ValueError(f"Missing fields {missing} in line {count}")
            if not item["content"]:
                raise ValueError(f"Empty content in line {count}")
    print(f"Validated {count} raw documents")
    if count == 0:
        raise ValueError("No documents generated")


def load_raw_to_clickhouse() -> None:
    execute("TRUNCATE TABLE IF EXISTS rag.raw_documents")
    execute("TRUNCATE TABLE IF EXISTS rag.rag_chunks")
    execute("TRUNCATE TABLE IF EXISTS rag.document_metrics")
    execute("TRUNCATE TABLE IF EXISTS rag.ml_results")
    run_cmd(["python", "/opt/airflow/scripts/load_raw_documents.py", "--input", DATASET_PATH])


def submit_spark_job(script: str) -> None:
    spark_submit = shutil.which("spark-submit")
    if not spark_submit:
        raise RuntimeError("spark-submit is not available in Airflow container")
    run_cmd([
        spark_submit,
        "--master",
        "spark://spark-master:7077",
        "--conf",
        "spark.pyspark.driver.python=/home/airflow/.local/bin/python3",
        "--conf",
        "spark.pyspark.python=/usr/bin/python3",
        "--conf",
        "spark.executorEnv.PYSPARK_PYTHON=/usr/bin/python3",
        "--conf",
        "spark.executorEnv.CLICKHOUSE_HOST=clickhouse",
        "--conf",
        "spark.executorEnv.CLICKHOUSE_HTTP_PORT=8123",
        script,
    ], env={
        "CLICKHOUSE_HOST": "clickhouse",
        "CLICKHOUSE_HTTP_PORT": "8123",
        "RAG_JSONL_PATH": DATASET_PATH,
        "PYSPARK_DRIVER_PYTHON": "/home/airflow/.local/bin/python3",
        "PYSPARK_PYTHON": "/usr/bin/python3",
    })


def submit_spark_chunking_job() -> None:
    submit_spark_job("/opt/airflow/spark_jobs/chunk_and_score.py")


def submit_spark_ml_job() -> None:
    submit_spark_job("/opt/airflow/spark_jobs/train_quality_regression.py")


def check_results() -> None:
    raw_count = int(query("SELECT count() FROM rag.raw_documents").strip())
    chunk_count = int(query("SELECT count() FROM rag.rag_chunks").strip())
    metrics_count = int(query("SELECT count() FROM rag.document_metrics").strip())
    ml_count = int(query("SELECT count() FROM rag.ml_results").strip())
    print(f"raw={raw_count}, chunks={chunk_count}, metrics={metrics_count}, ml={ml_count}")
    if min(raw_count, chunk_count, metrics_count, ml_count) <= 0:
        raise ValueError("Pipeline finished without expected ClickHouse results")


with DAG(
    dag_id="rag_success_pipeline",
    start_date=days_ago(1),
    schedule_interval=None,
    catchup=False,
    tags=["coursework", "rag", "cloudsim"],
) as dag:
    t1 = PythonOperator(task_id="generate_rag_documents", python_callable=generate_rag_documents)
    t2 = PythonOperator(task_id="validate_documents", python_callable=validate_documents)
    t3 = PythonOperator(task_id="load_raw_to_clickhouse", python_callable=load_raw_to_clickhouse)
    t4 = PythonOperator(task_id="submit_spark_chunking_job", python_callable=submit_spark_chunking_job)
    t5 = PythonOperator(task_id="submit_spark_ml_job", python_callable=submit_spark_ml_job)
    t6 = PythonOperator(task_id="check_results", python_callable=check_results)

    t1 >> t2 >> t3 >> t4 >> t5 >> t6
