import json
from pathlib import Path

FOLDERS = [
    "cloudsimplus_entities",
    "default_parametrs",
    "model_assembly_order",
    "planners",
    "ready_made_examples_of_models",
    "VM_placement_policies",
]

documents = []

for folder in FOLDERS:
    for path in Path(folder).glob("*.json"):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        documents.append({
            "platform": data.get("platform", "cloudsim_plus"),
            "doc_type": data.get("rag_doc_type", data.get("doc_type", "concept")),
            "title": data.get("doc_title", path.stem),
            "text": data.get("text_for_embedding", json.dumps(data.get("content", data), ensure_ascii=False)),
            "metadata": {
                "document_id": data.get("id", path.stem),
                "internal_doc_type": data.get("doc_type"),
                "source_file": str(path),
                "target_index": data.get("target_index", "kb_cloudsim_plus"),
                "pipeline": data.get("pipeline", "cloudsim_pipeline"),
                "source_examples": data.get("source_examples", [])
            }
        })

batch = {"documents": documents}

with open("rag_batch_upload_cloudsim_plus.json", "w", encoding="utf-8") as f:
    json.dump(batch, f, ensure_ascii=False, indent=2)

print(f"Created rag_batch_upload_cloudsim_plus.json with {len(documents)} documents")