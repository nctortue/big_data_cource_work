#!/usr/bin/env python3
import json
import os
import uuid
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from pyspark.ml.evaluation import RegressionEvaluator
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.regression import LinearRegression
from pyspark.sql import SparkSession
from pyspark.sql.types import DoubleType, LongType, StructField, StructType


def ch_url(query: str) -> str:
    host = os.getenv("CLICKHOUSE_HOST", "clickhouse")
    port = os.getenv("CLICKHOUSE_HTTP_PORT", "8123")
    params = {
        "user": os.getenv("CLICKHOUSE_USER", "default"),
        "password": os.getenv("CLICKHOUSE_PASSWORD", ""),
        "query": query,
    }
    return f"http://{host}:{port}/?{urllib.parse.urlencode(params)}"


def ch_query(sql: str) -> str:
    with urllib.request.urlopen(ch_url(sql), timeout=120) as response:
        return response.read().decode("utf-8")


def ch_insert(row: dict) -> None:
    data = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
    req = urllib.request.Request(ch_url("INSERT INTO rag.ml_results FORMAT JSONEachRow"), data=data, method="POST")
    with urllib.request.urlopen(req, timeout=120) as response:
        response.read()


def main() -> None:
    spark = SparkSession.builder.appName("cloudsim-rag-quality-regression").getOrCreate()
    spark.sparkContext.setLogLevel("INFO")
    rows_text = ch_query("""
        SELECT tokens_count, symbols_count, contains_java_code, cloudsim_terms_count, quality_score
        FROM rag.rag_chunks
        FORMAT JSONEachRow
    """)
    rows = []
    for line in rows_text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        rows.append({
            "tokens_count": int(item["tokens_count"]),
            "symbols_count": int(item["symbols_count"]),
            "contains_java_code": int(item["contains_java_code"]),
            "cloudsim_terms_count": int(item["cloudsim_terms_count"]),
            "quality_score": float(item["quality_score"]),
        })
    schema = StructType([
        StructField("tokens_count", LongType(), False),
        StructField("symbols_count", LongType(), False),
        StructField("contains_java_code", LongType(), False),
        StructField("cloudsim_terms_count", LongType(), False),
        StructField("quality_score", DoubleType(), False),
    ])
    df = spark.createDataFrame(rows, schema=schema)
    count = df.count()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    base = {
        "run_id": str(uuid.uuid4()),
        "model_name": "pyspark_linear_regression",
        "target_metric": "quality_score",
        "coef_tokens_count": 0.0,
        "coef_symbols_count": 0.0,
        "coef_contains_java_code": 0.0,
        "coef_cloudsim_terms_count": 0.0,
        "intercept": 0.0,
        "r2_score": 0.0,
        "created_at": now,
    }
    if count < 5:
        print(f"Not enough data for ML: {count} rows. Writing diagnostic row.")
        ch_insert({**base, "model_name": "diagnostic_not_enough_data"})
        spark.stop()
        return
    features = ["tokens_count", "symbols_count", "contains_java_code", "cloudsim_terms_count"]
    assembler = VectorAssembler(inputCols=features, outputCol="features")
    train = assembler.transform(df).select("features", "quality_score")
    model = LinearRegression(featuresCol="features", labelCol="quality_score", regParam=0.01).fit(train)
    predictions = model.transform(train)
    r2 = RegressionEvaluator(labelCol="quality_score", predictionCol="prediction", metricName="r2").evaluate(predictions)
    coefs = list(model.coefficients)
    result = {
        **base,
        "coef_tokens_count": float(coefs[0]),
        "coef_symbols_count": float(coefs[1]),
        "coef_contains_java_code": float(coefs[2]),
        "coef_cloudsim_terms_count": float(coefs[3]),
        "intercept": float(model.intercept),
        "r2_score": float(r2),
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    }
    ch_insert(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    spark.stop()


if __name__ == "__main__":
    main()
