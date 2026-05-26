CREATE DATABASE IF NOT EXISTS rag;

CREATE TABLE IF NOT EXISTS rag.raw_documents
(
    doc_id String,
    source_type String,
    source_path String,
    title String,
    language String,
    content String,
    created_at DateTime
)
ENGINE = MergeTree
ORDER BY (source_type, doc_id);

CREATE TABLE IF NOT EXISTS rag.rag_chunks
(
    chunk_id String,
    doc_id String,
    chunk_index UInt32,
    chunk_text String,
    tokens_count UInt32,
    symbols_count UInt32,
    contains_java_code UInt8,
    cloudsim_terms_count UInt32,
    quality_score Float32,
    created_at DateTime
)
ENGINE = MergeTree
ORDER BY (doc_id, chunk_index);

CREATE TABLE IF NOT EXISTS rag.document_metrics
(
    doc_id String,
    chunks_count UInt32,
    avg_chunk_size Float32,
    java_code_blocks_count UInt32,
    cloudsim_terms_count UInt32,
    rag_ready UInt8,
    processed_at DateTime
)
ENGINE = ReplacingMergeTree(processed_at)
ORDER BY doc_id;

CREATE TABLE IF NOT EXISTS rag.ml_results
(
    run_id String,
    model_name String,
    target_metric String,
    coef_tokens_count Float64,
    coef_symbols_count Float64,
    coef_contains_java_code Float64,
    coef_cloudsim_terms_count Float64,
    intercept Float64,
    r2_score Float64,
    created_at DateTime
)
ENGINE = MergeTree
ORDER BY (created_at, run_id);

CREATE TABLE IF NOT EXISTS rag.pipeline_runs
(
    run_id String,
    dag_id String,
    task_id String,
    status String,
    message String,
    created_at DateTime
)
ENGINE = MergeTree
ORDER BY (created_at, dag_id, task_id);
