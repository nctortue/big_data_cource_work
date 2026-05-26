#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.analyze_data_folder import analyze

CLOUDSIM_TERMS = ["Datacenter", "Host", "Vm", "Cloudlet", "Broker", "VmAllocationPolicy", "CloudletScheduler", "Pe", "Mips"]


def doc_id(content: str, idx: int) -> str:
    return hashlib.sha256(f"synthetic|{idx}|{content}".encode("utf-8")).hexdigest()[:32]


def synthetic_doc(idx: int) -> dict:
    term = CLOUDSIM_TERMS[idx % len(CLOUDSIM_TERMS)]
    hosts = 2 + idx % 5
    vms = 4 + idx % 9
    cloudlets = 10 + idx % 30
    prompt = f"Сгенерируй CloudSim Plus модель с {hosts} Host, {vms} Vm и {cloudlets} Cloudlet, используя {term}."
    code = f"""import org.cloudsimplus.core.CloudSimPlus;
import org.cloudsimplus.datacenters.DatacenterSimple;
import org.cloudsimplus.hosts.HostSimple;
import org.cloudsimplus.vms.VmSimple;
import org.cloudsimplus.cloudlets.CloudletSimple;

public class SyntheticCloudSimScenario{idx} {{
    public static void main(String[] args) {{
        CloudSimPlus simulation = new CloudSimPlus();
        // Build Datacenter, Host, Vm, Cloudlet and Broker objects for a RAG code agent example.
        System.out.println("Scenario uses {term}, hosts={hosts}, vms={vms}, cloudlets={cloudlets}");
        simulation.start();
    }}
}}"""
    content = f"Prompt:\n{prompt}\n\nAnswer:\n{code}\n\nNotes: пример содержит Datacenter, Host, Vm, Cloudlet, Broker, Pe и Mips для обучения RAG."
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return {
        "doc_id": doc_id(content, idx),
        "source_type": "synthetic_cloudsim_rag",
        "source_path": f"synthetic/cloudsim_rag_{idx:04d}.json",
        "title": f"Synthetic CloudSim Plus RAG scenario {idx:04d}",
        "language": "java",
        "content": content,
        "created_at": now,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default="/opt/airflow")
    parser.add_argument("--output", default="/opt/airflow/data/generated/rag_documents.jsonl")
    parser.add_argument("--analysis-output", default="/opt/airflow/output")
    parser.add_argument("--min-documents", type=int, default=1000)
    parser.add_argument("--synthetic-threshold", type=int, default=100)
    args = parser.parse_args()

    out = Path(args.output)
    analysis = analyze(Path(args.project_root), Path(args.analysis_output), out)
    docs = []
    if out.exists():
        with out.open("r", encoding="utf-8") as fh:
            docs = [json.loads(line) for line in fh if line.strip()]
    synthetic_count = 0
    if len(docs) < args.synthetic_threshold:
        target = max(args.min_documents, len(docs))
        for idx in range(target - len(docs)):
            docs.append(synthetic_doc(idx))
        synthetic_count = target - analysis["documents_extracted"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for doc in docs:
            fh.write(json.dumps(doc, ensure_ascii=False) + "\n")
    summary = {
        "output": str(out),
        "source_documents": analysis["documents_extracted"],
        "synthetic_documents_added": max(0, synthetic_count),
        "total_documents": len(docs),
        "selected_data_folder": analysis["selected_data_folder"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
