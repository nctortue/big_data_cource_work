#!/usr/bin/env python3
import argparse
import json

from scripts.clickhouse_http import execute, insert_json_each_row


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="/opt/airflow/data/generated/rag_documents.jsonl")
    parser.add_argument("--truncate", action="store_true")
    args = parser.parse_args()
    rows = []
    with open(args.input, "r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    if args.truncate:
        execute("TRUNCATE TABLE IF EXISTS rag.raw_documents")
    insert_json_each_row("rag.raw_documents", rows)
    print(f"Loaded {len(rows)} raw_documents")


if __name__ == "__main__":
    main()
