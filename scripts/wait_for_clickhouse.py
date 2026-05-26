#!/usr/bin/env python3
import time

from scripts.clickhouse_http import query


def main() -> None:
    deadline = time.time() + 120
    last_error = None
    while time.time() < deadline:
        try:
            if query("SELECT 1").strip() == "1":
                print("ClickHouse is ready")
                return
        except Exception as exc:
            last_error = exc
        time.sleep(2)
    raise SystemExit(f"ClickHouse is not ready: {last_error}")


if __name__ == "__main__":
    main()
