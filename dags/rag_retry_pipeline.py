from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago

from scripts.clickhouse_http import insert_json_each_row

STATE_PATH = Path("/opt/airflow/data/retry_state.txt")
SAMPLE_PATH = Path("/opt/airflow/data/generated/retry_sample.json")


def generate_retry_sample() -> None:
    SAMPLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    sample = {
        "doc_id": "retry-demo-doc",
        "source_type": "retry_demo",
        "source_path": "retry/demo.json",
        "title": "Retry enrichment demo",
        "language": "text",
        "content": "Airflow retry demo for CloudSim Plus RAG pipeline.",
        "created_at": "2026-05-24 00:00:00",
    }
    SAMPLE_PATH.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
    STATE_PATH.write_text("0", encoding="utf-8")
    print("Retry sample generated")


def unstable_enrichment() -> None:
    attempt = int(STATE_PATH.read_text(encoding="utf-8").strip() or "0") + 1
    STATE_PATH.write_text(str(attempt), encoding="utf-8")
    print(f"attempt number: {attempt}")
    if attempt <= 2:
        print("simulated failure")
        raise RuntimeError(f"Simulated failure on attempt {attempt}")
    sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    sample["content"] += "\nSuccessful retry: enrichment completed after simulated failures."
    SAMPLE_PATH.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
    print("successful retry")


def load_retry_result_to_clickhouse() -> None:
    sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    insert_json_each_row("rag.raw_documents", [sample])
    print("Retry result loaded to ClickHouse")


with DAG(
    dag_id="rag_retry_pipeline",
    start_date=days_ago(1),
    schedule_interval=None,
    catchup=False,
    tags=["coursework", "retry"],
) as dag:
    t1 = PythonOperator(task_id="generate_retry_sample", python_callable=generate_retry_sample)
    t2 = PythonOperator(
        task_id="unstable_enrichment",
        python_callable=unstable_enrichment,
        retries=3,
        retry_delay=timedelta(seconds=10),
    )
    t3 = PythonOperator(task_id="load_retry_result_to_clickhouse", python_callable=load_retry_result_to_clickhouse)

    t1 >> t2 >> t3
