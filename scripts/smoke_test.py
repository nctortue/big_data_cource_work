#!/usr/bin/env python3
from clickhouse_http import query


def scalar(sql: str) -> str:
    return query(sql).strip()


def main() -> None:
    print("ClickHouse:", scalar("SELECT 1"))
    tables = scalar("SHOW TABLES FROM rag")
    required = {"raw_documents", "rag_chunks", "document_metrics", "ml_results"}
    missing = required - set(tables.splitlines())
    if missing:
        raise SystemExit(f"Missing ClickHouse tables: {sorted(missing)}")
    raw_count = int(scalar("SELECT count() FROM rag.raw_documents"))
    chunk_count = int(scalar("SELECT count() FROM rag.rag_chunks"))
    ml_count = int(scalar("SELECT count() FROM rag.ml_results"))
    print(f"raw_documents={raw_count}, rag_chunks={chunk_count}, ml_results={ml_count}")
    if raw_count == 0:
        raise SystemExit("raw_documents is empty. Run rag_success_pipeline first.")
    if chunk_count == 0:
        raise SystemExit("rag_chunks is empty. Run Spark chunking job first.")
    if ml_count == 0:
        raise SystemExit("ml_results is empty. Run Spark ML job first.")
    print("Smoke test passed")


if __name__ == "__main__":
    main()
