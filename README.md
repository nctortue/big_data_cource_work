# Big Data RAG Pipeline для CloudSim Plus

Проект реализует локальный Docker Compose стенд для подготовки данных RAG кодового агента, который генерирует Java-модели CloudSim Plus. Pipeline находит исходную папку с данными, нормализует документы, загружает `raw_documents` в ClickHouse, запускает Spark Standalone обработку, считает чанки/метрики/ML и показывает результат в Grafana.

## Архитектура

`data source / data generator -> Airflow DAG -> ClickHouse raw_documents -> Spark master + 3 workers -> ClickHouse rag_chunks, document_metrics, ml_results -> Grafana dashboard -> PDF report`

## Анализ исходной папки с данными

Скрипт `scripts/analyze_data_folder.py` автоматически ищет вероятные папки данных: `./data`, `./dataset`, `./datasets`, `./input`, `./inputs`, `./raw_data`, `./resources`, `./docs/data`, а также оценивает другие верхнеуровневые директории по количеству поддерживаемых файлов.

В текущем репозитории найдена папка `database_cloudsimplus`.

- Всего файлов: 735.
- Вложенных директорий: 6.
- Распределение: `.java` - 414, `.json` - 319, `.md` - 1, `.py` - 1.
- Примеры полей JSON: `content`, `text_for_embedding`, `metadata`, `doc_title`, `rag_doc_type`, `content.code_template`, `content.constructor_patterns`, `content.defaults`.
- Извлечено документов: 735.
- Пропущено файлов: 0.
- Пустые файлы: 0.
- Оценка дубликатов по содержимому: 324.

Подробные отчеты создаются в `output/data_folder_analysis.json` и `output/data_folder_analysis.md`. Исходная папка не изменяется: нормализованный JSONL пишется отдельно в `/opt/airflow/data/generated/rag_documents.jsonl`.

Если исходных документов меньше 100, генератор автоматически дополняет корпус синтетическими CloudSim Plus / RAG документами до минимум 1000 записей.

## Требования

- Docker и Docker Compose.
- Python 3.10+ для локальных скриптов проверки.
- Свободные порты: `8080`, `8081`, `8123`, `9000`, `3000`.

## Запуск

```bash
docker compose up -d --build
docker compose ps
```

Airflow инициализируется сервисом `airflow-init`: создается БД, пользователь `admin/admin`, директории общего volume.

## Интерфейсы

- Airflow UI: `http://localhost:8080`, логин `admin`, пароль `admin`.
- Spark Master UI: `http://localhost:8081`.
- ClickHouse HTTP: `http://localhost:8123`.
- Grafana: `http://localhost:3000`, логин `admin`, пароль `admin`.

## Как запустить DAG

1. Откройте Airflow UI.
2. Включите и запустите `rag_success_pipeline`.
3. Дождитесь успешного выполнения цепочки:
   `generate_rag_documents -> validate_documents -> load_raw_to_clickhouse -> submit_spark_chunking_job -> submit_spark_ml_job -> check_results`.

DAG `rag_retry_pipeline` демонстрирует retry. Task `unstable_enrichment` первые две попытки падает, пишет в логах `attempt number` и `simulated failure`, затем завершает третью попытку сообщением `successful retry`.

## Проверка ClickHouse

Через HTTP:

```bash
curl "http://localhost:8123/?query=SELECT%20count()%20FROM%20rag.raw_documents"
curl "http://localhost:8123/?query=SELECT%20count()%20FROM%20rag.rag_chunks"
curl "http://localhost:8123/?query=SELECT%20*%20FROM%20rag.ml_results%20ORDER%20BY%20created_at%20DESC%20LIMIT%205"
```

Локальный smoke test:

```bash
python scripts/smoke_test.py
```

Если ClickHouse запущен в Docker и доступен по `localhost:8123`, тест проверит доступность, наличие таблиц, данные в `raw_documents`, `rag_chunks` и `ml_results`.

## Демонстрация отказа Spark worker

Остановить один worker:

```bash
docker stop spark-worker-2
```

Spark master оставит кластер доступным, а задачи будут выполняться на оставшихся worker при наличии ресурсов. Производительность снизится. Восстановление:

```bash
docker start spark-worker-2
```

Можно также использовать:

```bash
bash scripts/kill_one_spark_worker_demo.sh
```

## Grafana dashboard и алерты

Dashboard provisioning находится в `grafana/provisioning`, JSON dashboard - `grafana/dashboards/rag_cloudsim_dashboard.json`.

Панели:

- количество `raw_documents`;
- количество `rag_chunks`;
- средний `quality_score`;
- документы по `source_type`;
- распределение качества чанков;
- последние ML-результаты;
- процент RAG-ready документов.

SQL для алертов:

```sql
SELECT avg(quality_score) FROM rag.rag_chunks;
```

Алерт: значение меньше `0.4`.

```sql
SELECT count() FROM rag.raw_documents
WHERE created_at > now() - INTERVAL 30 MINUTE;
```

Алерт: значение равно `0`.

```sql
SELECT 100 * avg(1 - rag_ready) FROM rag.document_metrics;
```

Алерт: значение больше `30`.

Если плагин ClickHouse для Grafana не установился автоматически, добавьте datasource вручную: host `clickhouse`, native port `9000`, database `rag`, user `default`, password пустой.

## Генерация отчета

```bash
python scripts/create_report.py
```

Результат: `output/course_report.pdf`. Исходный текст отчета находится в `docs/report.md`.

## Полезные логи

```bash
docker compose logs airflow-scheduler
docker compose logs spark-master
docker compose logs spark-worker-1
docker compose logs clickhouse
```

## Troubleshooting

- Если Airflow не видит DAG, проверьте `docker compose logs airflow-scheduler`.
- Если Spark job не стартует, проверьте доступность `spark://spark-master:7077` и UI на `http://localhost:8081`.
- Если `smoke_test.py` запускается с хоста, используйте значения по умолчанию `localhost:8123`; внутри Docker используется `clickhouse:8123`.
- Если Grafana не показывает dashboard, дождитесь установки плагина `grafana-clickhouse-datasource` и перезапустите контейнер Grafana.
- Если исходная папка отсутствует, генератор не падает: он создаст синтетический корпус CloudSim Plus до 1000 документов.
