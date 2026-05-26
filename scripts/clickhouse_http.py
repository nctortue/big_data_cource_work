from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
import urllib.error


def ch_url(query: str) -> str:
    host = os.getenv("CLICKHOUSE_HOST", "localhost")
    port = os.getenv("CLICKHOUSE_HTTP_PORT", "8123")
    user = os.getenv("CLICKHOUSE_USER", "default")
    password = os.getenv("CLICKHOUSE_PASSWORD", "")
    params = {
        "user": user,
        "password": password,
        "query": query,
    }
    return f"http://{host}:{port}/?{urllib.parse.urlencode(params)}"


def query(sql: str) -> str:
    try:
        with urllib.request.urlopen(ch_url(sql), timeout=30) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"ClickHouse HTTP {exc.code}: {body}") from exc


def execute(sql: str) -> None:
    req = urllib.request.Request(ch_url(sql), data=b"", method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            response.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"ClickHouse HTTP {exc.code}: {body}") from exc


def insert_json_each_row(table: str, rows: list[dict], chunk_size: int = 1000) -> None:
    if not rows:
        return
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start:start + chunk_size]
        data = "\n".join(json.dumps(row, ensure_ascii=False) for row in chunk).encode("utf-8")
        sql = f"INSERT INTO {table} FORMAT JSONEachRow"
        req = urllib.request.Request(ch_url(sql), data=data, method="POST")
        with urllib.request.urlopen(req, timeout=120) as response:
            response.read()
