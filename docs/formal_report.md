# ОТЧЕТ ПО КУРСОВОЙ РАБОТЕ

Тема: «Подготовка данных для RAG-системы кодового агента CloudSim Plus»

## Введение

Проект представляет собой локальную платформу обработки больших данных для подготовки корпуса RAG-системы кодового агента. Архитектура включает Apache Airflow, Apache Spark Standalone, ClickHouse и Grafana.

## 1 Apache Airflow

Основной DAG `rag_success_pipeline` выполняет генерацию и нормализацию документов, загрузку в ClickHouse, запуск Spark jobs и проверку результата. Отдельный DAG `rag_retry_pipeline` демонстрирует retry-механизм.

## 2 Apache Spark и ClickHouse

Spark-кластер развернут как один master и три worker. Job `chunk_and_score.py` формирует `rag_chunks` и `document_metrics`. Job `train_quality_regression.py` обучает LinearRegression и пишет результат в `ml_results`.

## Итоговые результаты

- raw_documents: 735
- rag_chunks: 1232
- document_metrics: 735
- ml_results: 1
- RAG-ready: 100%

## Заключение

Проект реализует полный pipeline: исходные данные -> Airflow -> ClickHouse -> Spark -> ClickHouse -> Grafana.
