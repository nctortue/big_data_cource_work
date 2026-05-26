# Курсовая работа

**Тема:** подготовка данных для RAG-системы кодового агента, генерирующего имитационные модели CloudSim Plus  
**Дисциплина:** Big Data  
**Дата:** 24.05.2026

## 1. Введение

Проект реализует локальный Big Data pipeline для подготовки корпуса RAG кодового агента. Агент использует Java-примеры, описания сущностей, шаблоны параметров и сценарии CloudSim Plus, чтобы генерировать имитационные модели облачной инфраструктуры.

## 2. Цель и задачи

Цель работы - построить воспроизводимую систему обработки данных для RAG. Задачи: найти и нормализовать исходный корпус, загрузить `raw_documents` в ClickHouse, выполнить распределенную обработку Spark, сохранить чанки и метрики, обучить простую ML-модель и показать результаты в Grafana.

## 3. Архитектура решения

Поток данных: `data source / data generator -> Airflow DAG -> ClickHouse raw_documents -> Spark Standalone cluster -> ClickHouse rag_chunks, document_metrics, ml_results -> Grafana dashboard -> PDF report`.

Airflow управляет pipeline. ClickHouse хранит исходные данные и результаты обработки. Spark выполняет распределенную обработку. Grafana используется для наблюдаемости и демонстрации алертов.

## 4. Анализ исходной папки с данными

Автоматический анализ выполнен скриптом `scripts/analyze_data_folder.py`.

- Найденная папка: `database_cloudsimplus`.
- Всего файлов: 735.
- Вложенные директории: 6.
- Распределение по расширениям: `.java` - 414, `.json` - 319, `.md` - 1, `.py` - 1.
- Примеры JSON-полей: `content`, `text_for_embedding`, `metadata`, `doc_title`, `rag_doc_type`, `content.code_template`, `content.constructor_patterns`, `content.defaults`.
- Извлечено документов: 735.
- Пропущено файлов: 0.
- Пустые файлы: 0.
- Оценка дубликатов по содержимому: 324.

Так как исходных документов больше 100, синтетическое дополнение до 1000 записей не требуется. Механизм fallback-генерации реализован и включается автоматически, если документов меньше 100.

## 5. Описание данных для RAG кодового агента CloudSim Plus

`raw_documents` - исходный корпус RAG. В него попадают Java-примеры CloudSim Plus, Markdown-документация, JSON-контексты сущностей, параметры и сценарии сборки моделей. Для `.java` сохраняется полный исходный код, для `.json` извлекаются поля `content`, `text_for_embedding`, `prompt`, `answer`, `code`, `description` и родственные поля.

`rag_chunks` - чанки для retrieval. Spark делит документы на фрагменты примерно по 300-700 слов, считает признаки и quality score.

`document_metrics` - оценка пригодности документов для RAG: число чанков, средний размер, наличие Java-кода, количество терминов CloudSim Plus и флаг `rag_ready`.

`ml_results` - результат ML-обработки Spark: коэффициенты LinearRegression, intercept и R2 для прогноза `quality_score`.

## 6. Схема ClickHouse

Созданы таблицы `raw_documents`, `rag_chunks`, `document_metrics`, `ml_results` и вспомогательная `pipeline_runs`. Основной движок - `MergeTree`, для метрик документов используется `ReplacingMergeTree`.

## 7. Airflow: успешный DAG

DAG `rag_success_pipeline` запускается вручную и выполняет задачи:

1. `generate_rag_documents`
2. `validate_documents`
3. `load_raw_to_clickhouse`
4. `submit_spark_chunking_job`
5. `submit_spark_ml_job`
6. `check_results`

После завершения в ClickHouse должны быть заполнены `raw_documents`, `rag_chunks`, `document_metrics` и `ml_results`.

## 8. Airflow: DAG с retry

DAG `rag_retry_pipeline` содержит задачу `unstable_enrichment`, которая первые две попытки падает с исключением, пишет в лог `attempt number` и `simulated failure`, затем успешно завершается и пишет `successful retry`. Состояние хранится в `/opt/airflow/data/retry_state.txt`, `retries=3`, `retry_delay=10 секунд`.

## 9. Spark Standalone cluster: 1 master + 3 workers

В Docker Compose поднимаются `spark-master`, `spark-worker-1`, `spark-worker-2`, `spark-worker-3`. Job `chunk_and_score.py` делает `repartition(6)` и в логах каждой partition выводит partition id, hostname, количество документов и чанков. Это показывает параллельную обработку на worker-узлах.

## 10. Распределенная обработка и логи узлов

Spark читает JSONL из общего volume `/opt/airflow/data/generated/rag_documents.jsonl`. Каждый executor обрабатывает свою partition, считает чанки и признаки, затем пишет результаты в ClickHouse через HTTP `JSONEachRow`. В логах Spark видны worker host и partition id.

## 11. Что произойдет при остановке одного Spark worker

Если выполнить `docker stop spark-worker-2`, Spark master пометит worker как недоступный. Уже выполнявшиеся tasks на этом worker будут перепланированы на оставшиеся worker при наличии ресурсов. Производительность снизится, но job продолжит работу, если кластер имеет достаточно памяти и cores. Восстановление: `docker start spark-worker-2`.

## 12. ML-обработка на Spark

`train_quality_regression.py` читает `rag_chunks` из ClickHouse, собирает признаки `tokens_count`, `symbols_count`, `contains_java_code`, `cloudsim_terms_count`, обучает `LinearRegression` из `pyspark.ml` и записывает коэффициенты в `ml_results`. Если данных недостаточно, job пишет диагностическую запись и завершается без непонятного падения.

## 13. Дашборды и алерты

Grafana dashboard содержит панели: количество `raw_documents`, количество `rag_chunks`, средний `quality_score`, документы по `source_type`, распределение качества чанков, последние ML-результаты и процент RAG-ready документов.

Рекомендуемые алерты:

- `SELECT avg(quality_score) FROM rag.rag_chunks` меньше `0.4`.
- `SELECT count() FROM rag.raw_documents WHERE created_at > now() - INTERVAL 30 MINUTE` равно `0`.
- `SELECT 100 * avg(1 - rag_ready) FROM rag.document_metrics` больше `30`.

## 14. Инструкция запуска

Запуск проекта:

```bash
docker compose up -d --build
```

Открыть интерфейсы:

- Airflow: `http://localhost:8080`, логин `admin`, пароль `admin`.
- Spark Master UI: `http://localhost:8081`.
- ClickHouse HTTP: `http://localhost:8123`.
- Grafana: `http://localhost:3000`, логин `admin`, пароль `admin`.

В Airflow вручную запустить `rag_success_pipeline`, затем при необходимости `rag_retry_pipeline`.

## 15. Вывод

Проект закрывает полный цикл Big Data обработки корпуса RAG для CloudSim Plus: автоматический анализ исходной папки, нормализацию документов, оркестрацию Airflow, хранение в ClickHouse, распределенную обработку Spark, ML-оценку качества и визуализацию в Grafana.
