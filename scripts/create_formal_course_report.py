#!/usr/bin/env python3
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "course_report_formal.pdf"
MD_OUT = ROOT / "docs" / "formal_report.md"


def register_font() -> str:
    candidates = [
        Path("C:/Windows/Fonts/times.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
    ]
    for font in candidates:
        if font.exists():
            pdfmetrics.registerFont(TTFont("ReportFont", str(font)))
            return "ReportFont"
    return "Helvetica"


FONT = register_font()


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "title",
            parent=base["Normal"],
            fontName=FONT,
            fontSize=14,
            leading=18,
            alignment=TA_CENTER,
            spaceAfter=10,
        ),
        "center": ParagraphStyle(
            "center",
            parent=base["Normal"],
            fontName=FONT,
            fontSize=12,
            leading=15,
            alignment=TA_CENTER,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["Normal"],
            fontName=FONT,
            fontSize=12,
            leading=16,
            firstLineIndent=1.25 * cm,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
        ),
        "h1": ParagraphStyle(
            "h1",
            parent=base["Heading1"],
            fontName=FONT,
            fontSize=16,
            leading=20,
            alignment=TA_LEFT,
            spaceBefore=8,
            spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontName=FONT,
            fontSize=14,
            leading=18,
            spaceBefore=8,
            spaceAfter=8,
        ),
        "caption": ParagraphStyle(
            "caption",
            parent=base["Normal"],
            fontName=FONT,
            fontSize=11,
            leading=14,
            alignment=TA_CENTER,
            spaceBefore=4,
            spaceAfter=10,
        ),
        "toc": ParagraphStyle(
            "toc",
            parent=base["Normal"],
            fontName=FONT,
            fontSize=12,
            leading=18,
        ),
        "small": ParagraphStyle(
            "small",
            parent=base["Normal"],
            fontName=FONT,
            fontSize=10,
            leading=13,
        ),
    }


S = styles()


def p(text: str, style: str = "body"):
    return Paragraph(text, S[style])


def figure(caption: str, rows):
    data = [[Paragraph(cell, S["small"]) for cell in row] for row in rows]
    table = Table(data, colWidths=[5.2 * cm, 5.2 * cm, 5.2 * cm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#808080")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAEAEA")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, -1), FONT),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return [table, p(caption, "caption")]


def build_story():
    story = []

    story += [
        p("МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ", "center"),
        Spacer(1, 0.2 * cm),
        p("Санкт-Петербургский Политехнический университет Петра Великого", "center"),
        p("Институт компьютерных наук и кибербезопасности", "center"),
        Spacer(1, 0.3 * cm),
        p("Дисциплина «Анализ больших данных»", "center"),
        Spacer(1, 3.2 * cm),
        p("ОТЧЕТ ПО КУРСОВОЙ РАБОТЕ", "title"),
        p("«Подготовка данных для RAG-системы кодового агента CloudSim Plus»", "title"),
        Spacer(1, 2.5 * cm),
        p("Выполнил студент гр. ____________ ____________________", "center"),
        Spacer(1, 0.4 * cm),
        p("Руководитель", "center"),
        p("Преподаватель А.В. Константинов", "center"),
        Spacer(1, 4.0 * cm),
        p("Санкт-Петербург", "center"),
        p("2026", "center"),
        PageBreak(),
    ]

    story += [
        p("СОДЕРЖАНИЕ", "h1"),
        p("ВВЕДЕНИЕ ................................................ 3", "toc"),
        p("1 Apache Airflow ......................................... 4", "toc"),
        p("1.1 Постановка задачи .................................... 4", "toc"),
        p("1.2 Описание технической реализации ...................... 4", "toc"),
        p("1.3 Демонстрация работы ................................. 5", "toc"),
        p("2 Apache Spark и ClickHouse .............................. 6", "toc"),
        p("2.1 Постановка задачи .................................... 6", "toc"),
        p("2.2 Описание технической реализации ...................... 6", "toc"),
        p("2.3 Демонстрация работы ................................. 7", "toc"),
        p("ЗАКЛЮЧЕНИЕ ............................................... 8", "toc"),
        PageBreak(),
    ]

    story += [
        p("ВВЕДЕНИЕ", "h1"),
        p(
            "Проект представляет собой локальную платформу обработки больших данных для подготовки корпуса RAG-системы кодового агента. "
            "Кодовый агент должен использовать подготовленные документы для генерации Java-кода имитационных моделей на CloudSim Plus.",
        ),
        p(
            "Архитектура развернута в контейнеризованной среде Docker Compose и включает Apache Airflow для оркестрации задач, "
            "кластер Apache Spark Standalone для распределенной обработки, ClickHouse для хранения исходных документов и результатов, "
            "а также Grafana для визуализации метрик pipeline.",
        ),
        p(
            "Исходная папка с данными была найдена автоматически. В качестве корпуса использованы Java-примеры CloudSim Plus, "
            "структурированные JSON-контексты сущностей, Markdown-документация и вспомогательный код. В результате обработки "
            "получены таблицы raw_documents, rag_chunks, document_metrics и ml_results.",
        ),
        PageBreak(),
    ]

    story += [
        p("1 Apache Airflow", "h1"),
        p("1.1 Постановка задачи", "h2"),
        p(
            "Необходимо организовать управление конвейером подготовки данных для RAG: выполнить анализ исходной папки, "
            "нормализовать документы, загрузить их в ClickHouse, запустить Spark-обработку и проверить наличие итоговых результатов.",
        ),
        p(
            "Дополнительно требуется реализовать отдельный сценарий с ошибкой, при котором задача Airflow первые попытки падает, "
            "переходит в retry и затем завершается успешно.",
        ),
        p("1.2 Описание технической реализации", "h2"),
        p(
            "Оркестрация реализована двумя DAG. Основной DAG rag_success_pipeline состоит из задач generate_rag_documents, "
            "validate_documents, load_raw_to_clickhouse, submit_spark_chunking_job, submit_spark_ml_job и check_results.",
        ),
        p(
            "Скрипт scripts/analyze_data_folder.py автоматически выбирает наиболее вероятную папку данных. В проекте найдена "
            "папка database_cloudsimplus, содержащая 735 файлов: 414 Java-файлов, 319 JSON-файлов, один Markdown-файл и один "
            "вспомогательный Python-файл. После нормализации в ClickHouse загружается 735 документов.",
        ),
    ]
    story += figure(
        "Рисунок 1 — Последовательность задач DAG rag_success_pipeline",
        [
            ["generate_rag_documents", "validate_documents", "load_raw_to_clickhouse"],
            ["submit_spark_chunking_job", "submit_spark_ml_job", "check_results"],
        ],
    )
    story.append(PageBreak())
    story += [
        p("1.3 Демонстрация работы", "h2"),
        p(
            "В интерфейсе Airflow основной DAG запускается вручную. После выполнения начальных задач таблица raw_documents "
            "содержит 735 записей. Отдельный DAG rag_retry_pipeline демонстрирует механизм повторных попыток: задача "
            "unstable_enrichment имитирует сбой, после чего успешно завершается на последующей попытке.",
        ),
    ]
    story += figure(
        "Рисунок 2 — Проверка результата загрузки raw_documents",
        [
            ["Таблица", "Назначение", "Количество"],
            ["raw_documents", "Исходный корпус RAG", "735"],
            ["pipeline", "Статус проверки", "success"],
        ],
    )
    story.append(PageBreak())

    story += [
        p("2 Apache Spark и ClickHouse", "h1"),
        p("2.1 Постановка задачи", "h2"),
        p(
            "Необходимо выполнить распределенную обработку корпуса RAG, сформировать чанки для retrieval, рассчитать признаки качества "
            "и обучить простую ML-модель на Spark с записью результатов обратно в ClickHouse.",
        ),
        p("2.2 Описание технической реализации", "h2"),
        p(
            "Spark развернут в режиме Standalone: один master-узел и три worker-узла. Каждый worker получает одно ядро и 1 ГБ памяти. "
            "Задача chunk_and_score.py читает JSONL-файл из общего volume, выполняет repartition(6), делит документы на чанки и "
            "пишет результаты в ClickHouse через HTTP interface.",
        ),
        p(
            "Для каждого чанка рассчитываются tokens_count, symbols_count, contains_java_code, cloudsim_terms_count и quality_score. "
            "После этого формируется таблица document_metrics, где хранится число чанков, средний размер, количество терминов CloudSim Plus "
            "и флаг rag_ready.",
        ),
    ]
    story += figure(
        "Рисунок 3 — Структура Spark-кластера",
        [
            ["Узел", "Роль", "Ресурсы"],
            ["spark-master", "Планирование задач", "7077 / Web UI 8081"],
            ["spark-worker-1..3", "Выполнение partition", "1 core, 1 GB RAM"],
        ],
    )
    story.append(PageBreak())
    story += [
        p(
            "ML-обработка реализована в train_quality_regression.py. Spark читает признаки из rag_chunks, обучает LinearRegression "
            "для прогноза quality_score и записывает коэффициенты модели, intercept и R2 в таблицу ml_results.",
        ),
        p("2.3 Демонстрация работы", "h2"),
        p(
            "После выполнения pipeline в ClickHouse записаны 735 исходных документов, 1232 чанка, 735 строк метрик документов и одна "
            "строка результата ML-модели. Grafana dashboard отображает количество документов, число чанков, среднее качество, "
            "процент RAG-ready документов, распределение по source_type и последние ML-результаты.",
        ),
    ]
    story += figure(
        "Рисунок 4 — Итоговые таблицы ClickHouse после выполнения pipeline",
        [
            ["Таблица", "Содержимое", "Строк"],
            ["raw_documents", "Исходный корпус", "735"],
            ["rag_chunks", "Чанки для retrieval", "1232"],
            ["document_metrics", "Метрики пригодности", "735"],
            ["ml_results", "Результат Spark ML", "1"],
        ],
    )
    story += figure(
        "Рисунок 5 — Основные показатели Grafana dashboard",
        [
            ["Показатель", "Значение", "Интерпретация"],
            ["Avg quality_score", "1.000", "Высокое качество чанков"],
            ["RAG-ready", "100%", "Все документы пригодны"],
        ],
    )
    story.append(PageBreak())

    story += [
        p("ЗАКЛЮЧЕНИЕ", "h1"),
        p(
            "В рамках курсовой работы реализована локальная Big Data платформа подготовки данных для RAG-системы кодового агента. "
            "Исходные данные CloudSim Plus были автоматически обнаружены, проанализированы и приведены к единому формату raw_documents.",
        ),
        p(
            "Apache Airflow управляет последовательностью задач, ClickHouse хранит исходные документы и результаты обработки, "
            "Apache Spark выполняет распределенное чанкирование и ML-обработку, а Grafana используется для наблюдаемости. "
            "Smoke test подтвердил работоспособность проекта: raw_documents=735, rag_chunks=1232, ml_results=1.",
        ),
        p(
            "Также реализован отдельный DAG для демонстрации retry-механизма и предусмотрен сценарий отказа одного Spark worker. "
            "Таким образом, проект удовлетворяет требованиям к локально запускаемому Big Data pipeline под Docker Compose.",
        ),
    ]
    return story


def build_markdown() -> None:
    text = """# ОТЧЕТ ПО КУРСОВОЙ РАБОТЕ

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
"""
    MD_OUT.write_text(text, encoding="utf-8")


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    build_markdown()
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    doc.build(build_story())
    print(f"Formal report written to {OUT}")
    print(f"Markdown summary written to {MD_OUT}")


if __name__ == "__main__":
    main()
