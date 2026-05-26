#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SUPPORTED_EXTENSIONS = {".java", ".md", ".txt", ".json", ".jsonl", ".csv", ".py", ".yaml", ".yml", ".xml"}
PREFERRED_DIRS = ["data", "dataset", "datasets", "input", "inputs", "raw_data", "resources", "docs/data"]
CONTENT_FIELDS = ["content", "text", "body", "code", "answer", "prompt", "completion", "documentation", "description", "text_for_embedding"]
CLOUDSIM_TERMS = ["CloudSim", "CloudSimPlus", "Datacenter", "Host", "Vm", "Cloudlet", "Broker", "VmAllocationPolicy", "CloudletScheduler", "Pe", "Mips"]


def read_text(path: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "cp1251", "latin-1"):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("unknown", b"", 0, 1, "cannot decode as text")


def is_binary(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            chunk = fh.read(2048)
        return b"\x00" in chunk
    except OSError:
        return True


def stable_id(rel_path: str, record: str, content: str) -> str:
    value = f"{rel_path}|{record}|{content}".encode("utf-8", errors="ignore")
    return hashlib.sha256(value).hexdigest()[:32]


def project_relative(project_root: Path, path: Path) -> str:
    return path.resolve().relative_to(project_root.resolve()).as_posix()


def detect_language_from_code(text: str, fallback: str = "json") -> str:
    java_markers = ["public class", "new Datacenter", "new Vm", "Cloudlet", "org.cloudsimplus", "CloudSimPlus"]
    return "java" if any(marker in text for marker in java_markers) else fallback


def flatten_values(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(flatten_values(item) for item in value)
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            if isinstance(item, (str, int, float, bool)):
                parts.append(f"{key}: {item}")
            elif isinstance(item, (list, dict)):
                nested = flatten_values(item)
                if nested:
                    parts.append(f"{key}: {nested}")
        return "\n".join(parts)
    if value is None:
        return ""
    return str(value)


def find_keys(obj: Any, prefix: str = "") -> set[str]:
    keys = set()
    if isinstance(obj, dict):
        for key, value in obj.items():
            full_key = f"{prefix}.{key}" if prefix else str(key)
            keys.add(full_key)
            keys |= find_keys(value, full_key)
    elif isinstance(obj, list):
        for item in obj[:20]:
            keys |= find_keys(item, prefix)
    return keys


def title_from_markdown(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.strip().startswith("#"):
            return line.strip("# ").strip() or fallback
    return fallback


def make_doc(project_root: Path, path: Path, record: str, source_type: str, language: str, title: str, content: str) -> dict[str, Any]:
    rel = project_relative(project_root, path)
    created = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return {
        "doc_id": stable_id(rel, record, content),
        "source_type": source_type,
        "source_path": rel,
        "title": title[:300],
        "language": language,
        "content": content,
        "created_at": created,
    }


def extract_json_documents(project_root: Path, path: Path, obj: Any, record: str) -> list[dict[str, Any]]:
    docs = []
    title = str(obj.get("doc_title") or obj.get("title") or obj.get("id") or path.name) if isinstance(obj, dict) else path.name
    if isinstance(obj, dict):
        prompt = flatten_values(obj.get("prompt"))
        answer = flatten_values(obj.get("answer") or obj.get("completion"))
        if prompt and answer:
            content = f"Prompt:\n{prompt}\n\nAnswer:\n{answer}"
            docs.append(make_doc(project_root, path, record, "rag_prompt_answer", detect_language_from_code(content), title, content))
            return docs
        selected = []
        for field in CONTENT_FIELDS:
            if field in obj:
                value = flatten_values(obj[field])
                if value:
                    selected.append(f"{field}: {value}" if field not in ("content", "text", "body", "code") else value)
        content = "\n\n".join(selected).strip()
        if not content:
            content = json.dumps(obj, ensure_ascii=False, indent=2)
        source_type = "cloudsim_json_context" if any(term.lower() in content.lower() for term in CLOUDSIM_TERMS) else "json_document"
        docs.append(make_doc(project_root, path, record, source_type, detect_language_from_code(content), title, content))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            docs.extend(extract_json_documents(project_root, path, item, f"{record}.{idx}"))
    else:
        content = json.dumps(obj, ensure_ascii=False, indent=2)
        docs.append(make_doc(project_root, path, record, "json_document", "json", path.name, content))
    return docs


def extract_file(project_root: Path, path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    ext = path.suffix.lower()
    info = {"path": project_relative(project_root, path), "status": "ok", "reason": "", "documents": 0, "fields": []}
    docs: list[dict[str, Any]] = []
    if path.stat().st_size == 0:
        info.update(status="skipped", reason="empty_file")
        return docs, info
    if ext not in SUPPORTED_EXTENSIONS:
        info.update(status="skipped", reason=f"unsupported_extension:{ext or '[none]'}")
        return docs, info
    if is_binary(path):
        info.update(status="skipped", reason="binary_file")
        return docs, info
    try:
        if ext == ".java":
            text = read_text(path)
            st = "cloudsim_java_code" if any(term in text for term in CLOUDSIM_TERMS) else "java_code"
            docs.append(make_doc(project_root, path, "file", st, "java", path.name, text))
        elif ext == ".md":
            text = read_text(path)
            docs.append(make_doc(project_root, path, "file", "markdown_documentation", "markdown", title_from_markdown(text, path.name), text))
        elif ext == ".txt":
            text = read_text(path)
            docs.append(make_doc(project_root, path, "file", "text_documentation", "text", path.name, text))
        elif ext in (".py", ".yaml", ".yml", ".xml"):
            text = read_text(path)
            language = {".py": "python", ".yaml": "yaml", ".yml": "yaml", ".xml": "xml"}[ext]
            docs.append(make_doc(project_root, path, "file", "config_or_auxiliary_code", language, path.name, text))
        elif ext == ".json":
            obj = json.loads(read_text(path))
            info["fields"] = sorted(find_keys(obj))[:80]
            docs.extend(extract_json_documents(project_root, path, obj, "json"))
        elif ext == ".jsonl":
            for line_no, line in enumerate(read_text(path).splitlines(), start=1):
                if not line.strip():
                    continue
                obj = json.loads(line)
                info["fields"] = sorted(set(info["fields"]) | find_keys(obj))[:80]
                docs.extend(extract_json_documents(project_root, path, obj, f"line_{line_no}"))
        elif ext == ".csv":
            text = read_text(path)
            reader = csv.DictReader(text.splitlines())
            info["fields"] = list(reader.fieldnames or [])
            for idx, row in enumerate(reader, start=1):
                chosen = [row.get(col, "") for col in CONTENT_FIELDS if row.get(col)]
                if not chosen:
                    chosen = [value for value in row.values() if isinstance(value, str) and value.strip()]
                content = "\n".join(chosen).strip()
                if content:
                    docs.append(make_doc(project_root, path, f"row_{idx}", "csv_row_document", detect_language_from_code(content, "text"), path.name, content))
    except Exception as exc:
        info.update(status="skipped", reason=f"parse_error:{type(exc).__name__}:{exc}")
        return [], info
    info["documents"] = len(docs)
    return docs, info


def candidate_dirs(project_root: Path) -> list[Path]:
    candidates = []
    for name in PREFERRED_DIRS:
        path = project_root / name
        if path.exists() and path.is_dir():
            candidates.append(path)
    for child in project_root.iterdir():
        if child.is_dir() and not child.name.startswith(".") and child.name not in {"dags", "scripts", "spark_jobs", "clickhouse", "grafana", "output", "docs", "data_generator"}:
            candidates.append(child)
    seen = []
    for item in candidates:
        if item not in seen:
            seen.append(item)
    return seen


def score_dir(path: Path) -> tuple[int, int]:
    files = [p for p in path.rglob("*") if p.is_file()]
    supported = sum(1 for p in files if p.suffix.lower() in SUPPORTED_EXTENSIONS)
    return supported, len(files)


def analyze(project_root: Path, output_dir: Path, raw_output: Path | None = None) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    candidates = [{"path": project_relative(project_root, p), "supported_files": score_dir(p)[0], "total_files": score_dir(p)[1]} for p in candidate_dirs(project_root)]
    selected = max(candidates, key=lambda x: (x["supported_files"], x["total_files"]), default=None)
    docs: list[dict[str, Any]] = []
    skipped = []
    field_examples = defaultdict(set)
    duplicate_hashes = Counter()
    directories = []
    ext_counter = Counter()
    total_files = 0
    if selected:
        root = project_root / selected["path"]
        directories = [project_relative(project_root, p) for p in root.rglob("*") if p.is_dir()]
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            total_files += 1
            ext_counter[path.suffix.lower() or "[no_ext]"] += 1
            extracted, info = extract_file(project_root, path)
            if info["fields"]:
                field_examples[path.suffix.lower()].update(info["fields"])
            if info["status"] == "skipped":
                skipped.append(info)
            docs.extend(extracted)
            if extracted:
                duplicate_hashes[hashlib.sha256(extracted[0]["content"].encode("utf-8", errors="ignore")).hexdigest()] += 1
    duplicates = sum(count - 1 for count in duplicate_hashes.values() if count > 1)
    if raw_output:
        raw_output.parent.mkdir(parents=True, exist_ok=True)
        with raw_output.open("w", encoding="utf-8") as fh:
            for doc in docs:
                fh.write(json.dumps(doc, ensure_ascii=False) + "\n")
    analysis = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project_root": str(project_root),
        "candidate_folders": candidates,
        "selected_data_folder": selected["path"] if selected else None,
        "total_files": total_files,
        "directories": directories,
        "nested_directories_count": len(directories),
        "extensions": dict(sorted(ext_counter.items())),
        "supported_extensions": sorted(SUPPORTED_EXTENSIONS),
        "field_examples": {k: sorted(v)[:30] for k, v in field_examples.items()},
        "documents_extracted": len(docs),
        "skipped_files_count": len(skipped),
        "skipped_files": skipped,
        "empty_files": [item for item in skipped if item["reason"] == "empty_file"],
        "duplicate_content_estimate": duplicates,
        "raw_documents_output": str(raw_output) if raw_output else None,
    }
    (output_dir / "data_folder_analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [
        "# Анализ исходной папки с данными",
        "",
        f"- Путь к найденной папке: `{analysis['selected_data_folder']}`",
        f"- Всего файлов: {analysis['total_files']}",
        f"- Вложенных директорий: {analysis['nested_directories_count']}",
        f"- Документов извлечено: {analysis['documents_extracted']}",
        f"- Файлов пропущено: {analysis['skipped_files_count']}",
        f"- Оценка дубликатов по содержимому: {analysis['duplicate_content_estimate']}",
        "",
        "## Распределение по расширениям",
        "",
    ]
    for ext, count in analysis["extensions"].items():
        md.append(f"- `{ext}`: {count}")
    md += ["", "## Примеры найденных полей", ""]
    for ext, fields in analysis["field_examples"].items():
        md.append(f"- `{ext}`: {', '.join(fields[:20])}")
    md += ["", "## Пропущенные файлы", ""]
    if skipped:
        for item in skipped[:100]:
            md.append(f"- `{item['path']}`: {item['reason']}")
    else:
        md.append("- Нет пропущенных файлов.")
    (output_dir / "data_folder_analysis.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(analysis, ensure_ascii=False, indent=2))
    return analysis


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--raw-output", default="")
    args = parser.parse_args()
    analyze(Path(args.project_root).resolve(), Path(args.output_dir).resolve(), Path(args.raw_output).resolve() if args.raw_output else None)


if __name__ == "__main__":
    main()
