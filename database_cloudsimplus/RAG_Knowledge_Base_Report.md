# Отчёт о базе знаний RAG для CloudSim Plus

## 1. Цель работы

Подготовлена локальная база знаний для RAG-системы, которая работает в pipeline `User Request -> Router -> RAG -> Code Agent`. База предназначена для кодового агента, генерирующего Java-модели CloudSim Plus, а не для прямых ответов пользователю.

## 2. Почему база не является Q&A

Документы не оформлены как вопросы и ответы. Каждый JSON хранит строительный блок генерации: API-сущность, параметры, порядок сборки модели, scheduler, VM allocation policy или готовый composition pattern. Такой формат позволяет кодовому агенту получать структурированный контекст и собирать Java-код по правилам CloudSim Plus.

## 3. Pipeline

Поток обработки: `User Request -> Router -> RAG -> Code Agent`.

Router определяет `domain`, `target_index` и `pipeline`. Он не выполняет retrieval, не добавляет контекст и не изменяет исходный query.

RAG получает исходный `query`, `platform=cloudsim_plus` и `top_k`, затем ищет только внутри доменной партиции `kb_cloudsim_plus`, ранжирует документы и возвращает структурированный контекст.

Code Agent получает JSON-контексты и рядом лежащие Java-примеры, после чего генерирует финальный Java-код модели CloudSim Plus.

## 4. Структура папок

- `cloudsimplus_entities/`: entity_context для CloudSim Plus API и скопированные Java-примеры использования сущностей.
- `default_parametrs/`: configuration_context с параметрами RAM, BW, storage, MIPS, counts и размерами Cloudlet.
- `model_assembly_order/`: generation_flow с порядком создания simulation, datacenter, hosts, broker, VMs, cloudlets, submissions и output.
- `planners/`: scheduler_context для `CloudletScheduler*` и `VmScheduler*`.
- `ready_made_examples_of_models/`: composition_pattern для полезных Java-примеров с реальными code_template.
- `VM_placement_policies/`: allocation_policy_context для `VmAllocationPolicy*`.

## 5. Структура JSON

Каждый JSON содержит обязательные поля `id`, `doc_title`, `platform`, `domain`, `target_index`, `pipeline`, `doc_type`, `rag_doc_type`, `target_consumer`, `source_repository`, `source_examples`, `text_for_embedding`, `metadata` и `content`.

`platform`, `domain`, `target_index` и `pipeline` нужны для partition-based RAG и маршрутизации в `kb_cloudsim_plus`. `doc_type` хранит внутренний тип документа, а `rag_doc_type` используется endpoint загрузки и retrieval. `text_for_embedding` является текстом для векторизации. `source_examples` связывает JSON с исходным и скопированным Java-файлом.

## 6. Зачем рядом лежат Java-примеры

JSON хранит компактный структурированный контекст, а `.java` файл рядом хранит полный источник. Если кодовому агенту нужно больше деталей, он может открыть путь из `source_examples[].copied_to` и взять полный пример без повторного сканирования исходного репозитория.

## 7. Batch upload

Создан файл `rag_batch_upload_cloudsim_plus.json` для endpoint `POST /documents/batch_upload`. Каждый элемент `documents[]` использует:

- `platform=cloudsim_plus`;
- `doc_type`, равный `rag_doc_type` исходного JSON;
- `title` из `doc_title`;
- `text` на основе `text_for_embedding` и summary structured content;
- `metadata` с `document_id`, `internal_doc_type`, `source_json`, `source_examples`, `target_index` и `pipeline`.

## 8. Как RAG выбирает контекст

Для запроса на генерацию модели RAG должен выбрать документы по намерению: `generation_flow` для порядка сборки, `composition_pattern` для готового шаблона, `entity_context` для классов CloudSim Plus, `configuration_context` для параметров, `scheduler_context` для scheduling и `allocation_policy_context` для placement.

## 9. Пример сценария

Пользователь: `Сгенерируй модель CloudSim Plus с 2 Host, 5 VM и 10 Cloudlet`.

Router возвращает:

```json
{
  "domain": "cloudsim_plus",
  "target_index": "kb_cloudsim_plus",
  "pipeline": "cloudsim_pipeline",
  "confidence": 0.92
}
```

RAG request:

```json
{
  "query": "Сгенерируй модель CloudSim Plus с 2 Host, 5 VM и 10 Cloudlet",
  "platform": "cloudsim_plus",
  "top_k": 5
}
```

RAG должен извлечь `generation_flow`, подходящий `composition_pattern`, `entity_context` для `HostSimple`, `VmSimple`, `CloudletSimple`, `DatacenterSimple`, `DatacenterBrokerSimple`, `configuration_context`, а также scheduler/allocation policy документы при необходимости. Кодовый агент использует эти JSON и Java-примеры для генерации Java simulation code.

## 10. Ограничения текущей базы

- Данные взяты только из `cloudsimplus-examples-master`.
- Javadoc CloudSim Plus пока не добавлен.
- Официальная документация и FAQ пока не добавлены.
- Error prevention contexts можно расширить отдельным слоем.

## 11. Рекомендации

- Добавить Javadoc основных классов CloudSim Plus.
- Добавить официальную документацию по scheduler и allocation policy.
- Добавить больше `error_prevention_context`.
- Добавить compile-check шаблоны для сгенерированных моделей.


