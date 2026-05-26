#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from pyspark import TaskContext
from pyspark.sql import SparkSession

CLOUDSIM_TERMS = ["CloudSim", "CloudSimPlus", "Datacenter", "Host", "Vm", "Cloudlet", "Broker", "VmAllocationPolicy", "CloudletScheduler", "Pe", "Mips"]


def ch_url(query: str) -> str:
    host = os.getenv("CLICKHOUSE_HOST", "clickhouse")
    port = os.getenv("CLICKHOUSE_HTTP_PORT", "8123")
    params = {
        "user": os.getenv("CLICKHOUSE_USER", "default"),
        "password": os.getenv("CLICKHOUSE_PASSWORD", ""),
        "query": query,
    }
    return f"http://{host}:{port}/?{urllib.parse.urlencode(params)}"


def ch_post(table: str, rows: list[dict]) -> None:
    if not rows:
        return
    data = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows).encode("utf-8")
    req = urllib.request.Request(ch_url(f"INSERT INTO {table} FORMAT JSONEachRow"), data=data, method="POST")
    with urllib.request.urlopen(req, timeout=120) as response:
        response.read()


def split_chunks(text: str, min_words: int = 300, max_words: int = 700) -> list[str]:
    words = re.findall(r"\S+", text or "")
    if not words:
        return []
    chunks = []
    step = max_words
    for start in range(0, len(words), step):
        piece = words[start:start + max_words]
        if len(piece) < min_words and chunks:
            chunks[-1] += " " + " ".join(piece)
        else:
            chunks.append(" ".join(piece))
    return chunks


def score_chunk(text: str) -> dict:
    tokens = len(re.findall(r"\S+", text))
    symbols = len(text)
    term_count = sum(text.lower().count(term.lower()) for term in CLOUDSIM_TERMS)
    contains_java = int(any(marker in text for marker in ["public class", "import org.cloudsimplus", "new Vm", "new Cloudlet", ";"]))
    length_score = 1.0 if 250 <= tokens <= 750 else max(0.2, 1.0 - abs(tokens - 500) / 800)
    quality = min(1.0, 0.25 + min(term_count, 12) * 0.045 + contains_java * 0.25 + length_score * 0.25)
    return {
        "tokens_count": tokens,
        "symbols_count": symbols,
        "contains_java_code": contains_java,
        "cloudsim_terms_count": term_count,
        "quality_score": float(round(quality, 4)),
    }


def process_partition(rows_iter):
    partition_id = TaskContext.get().partitionId() if TaskContext.get() else -1
    host = socket.gethostname()
    chunk_rows = []
    metrics = {}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    docs_seen = 0
    for row in rows_iter:
        item = row.asDict()
        docs_seen += 1
        chunks = split_chunks(item.get("content") or "")
        if not chunks:
            continue
        metrics[item["doc_id"]] = {"sizes": [], "java": 0, "terms": 0}
        for idx, chunk in enumerate(chunks):
            features = score_chunk(chunk)
            chunk_id = hashlib.sha256(f"{item['doc_id']}|{idx}|{chunk}".encode("utf-8", errors="ignore")).hexdigest()[:32]
            chunk_rows.append({
                "chunk_id": chunk_id,
                "doc_id": item["doc_id"],
                "chunk_index": idx,
                "chunk_text": chunk,
                "created_at": now,
                **features,
            })
            metrics[item["doc_id"]]["sizes"].append(features["symbols_count"])
            metrics[item["doc_id"]]["java"] += features["contains_java_code"]
            metrics[item["doc_id"]]["terms"] += features["cloudsim_terms_count"]
    metric_rows = []
    for doc_id, values in metrics.items():
        count = len(values["sizes"])
        avg_size = sum(values["sizes"]) / count if count else 0
        metric_rows.append({
            "doc_id": doc_id,
            "chunks_count": count,
            "avg_chunk_size": float(round(avg_size, 2)),
            "java_code_blocks_count": values["java"],
            "cloudsim_terms_count": values["terms"],
            "rag_ready": int(count > 0 and values["terms"] > 0),
            "processed_at": now,
        })
    ch_post("rag.rag_chunks", chunk_rows)
    ch_post("rag.document_metrics", metric_rows)
    print(f"partition={partition_id} host={host} docs={docs_seen} chunks={len(chunk_rows)}")
    return iter([(partition_id, host, docs_seen, len(chunk_rows))])


def main() -> None:
    input_path = os.getenv("RAG_JSONL_PATH", "/opt/airflow/data/generated/rag_documents.jsonl")
    spark = SparkSession.builder.appName("cloudsim-rag-chunk-and-score").getOrCreate()
    spark.sparkContext.setLogLevel("INFO")
    df = spark.read.json(input_path).repartition(6)
    summary = df.rdd.mapPartitions(process_partition).collect()
    print("Distributed partition summary:", summary)
    spark.stop()


if __name__ == "__main__":
    main()
