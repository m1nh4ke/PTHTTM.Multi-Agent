import argparse
import csv
import hashlib
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx


def snapshot(client):
    docs = client.get("/documents").json()
    return hashlib.sha256(json.dumps(sorted((d["id"], d["version"], d["content_hash"], d["status"], d["embedding_fingerprint"]) for d in docs)).encode()).hexdigest()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="So sánh baseline/multi-agent; mock chỉ kiểm tra luồng.")
    parser.add_argument("--api", default="http://127.0.0.1:8000/api")
    parser.add_argument("--split", choices=["development", "held_out"], default="development")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "results")
    args = parser.parse_args()
    questions = [json.loads(line) for line in Path(__file__).with_name("questions.jsonl").read_text(encoding="utf-8").splitlines()]
    questions = [q for q in questions if q["split"] == args.split][:args.limit or None]
    args.output.mkdir(parents=True, exist_ok=True)
    results = []
    with httpx.Client(base_url=args.api, timeout=150) as client:
        config = client.get("/config/public").json()
        kb = snapshot(client)
        for item in questions:
            for pipeline in ["baseline", "multi_agent"]:
                cid = client.post("/conversations").json()["id"]
                for turn in item["history"]:
                    client.post("/chat", json={"conversation_id": cid, "message": turn["question"], "pipeline": pipeline, "use_rules": False})
                start = time.monotonic()
                response = client.post("/chat", json={"conversation_id": cid, "message": item["question"], "pipeline": pipeline, "use_rules": False})
                payload = response.json()
                required = set(item["required_evidence_ids"])
                recall = None
                if required:
                    retrieved = client.post("/search", json={"query": payload.get("standalone_question") or item["question"]}).json()
                    found = {e["chunk_id"] for e in retrieved.get("evidence", [])}
                    recall = len(required & found) / len(required)
                results.append({"question_id": item["id"], "pipeline": pipeline, "mode": config["mode"], "split": args.split,
                    "kb_snapshot": kb, "latency_seconds": time.monotonic()-start, "http_status": response.status_code,
                    "expected_behavior": item["expected_behavior"], "response": payload,
                    "behavior_match": payload.get("status") == item["expected_behavior"],
                    "recall_at_k": recall, "human_correctness": None, "human_completeness": None, "human_citation_support": None})
        if snapshot(client) != kb:
            raise RuntimeError("KB đổi trong lúc đo; kết quả không được so sánh.")
    summary = {"mode": config["mode"], "split": args.split, "kb_snapshot": kb, "config": config,
               "timestamp": datetime.now(timezone.utc).isoformat(), "quality_claim": "Mock chỉ đo luồng; chưa chứng minh chất lượng model." if config["mode"] == "mock" else "Chờ chấm thủ công theo rubric; không phải thẩm định lâm sàng.", "pipelines": {}}
    for pipeline in ["baseline", "multi_agent"]:
        rows = [r for r in results if r["pipeline"] == pipeline]
        latencies = sorted(r["latency_seconds"] for r in rows)
        summary["pipelines"][pipeline] = {"requests": len(rows), "latency_median": statistics.median(latencies) if latencies else None,
            "latency_p95": latencies[max(0, int(len(latencies)*0.95+0.999)-1)] if latencies else None,
            "api_attempts": sum(r["response"].get("usage", {}).get("llm_attempt_count", 0) for r in rows),
            "quota_errors": sum(r["response"].get("error_code") == "quota" for r in rows),
            "request_errors": sum(r["response"].get("status") == "error" for r in rows),
            "input_tokens": sum(r["response"]["usage"]["input_tokens"] for r in rows) if rows and all(r["response"].get("usage", {}).get("input_tokens") is not None for r in rows) else None,
            "output_tokens": sum(r["response"]["usage"]["output_tokens"] for r in rows) if rows and all(r["response"].get("usage", {}).get("output_tokens") is not None for r in rows) else None,
            "behavior_matches": sum(r["behavior_match"] for r in rows), "quality_scores": None,
            "recall_at_k": statistics.mean(r["recall_at_k"] for r in rows if r["recall_at_k"] is not None) if any(r["recall_at_k"] is not None for r in rows) else None}
    prefix = config["mode"] + "_" + args.split
    (args.output / f"{prefix}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in results)+"\n", encoding="utf-8")
    (args.output / f"{prefix}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    with (args.output / f"{prefix}_review.csv").open("w", newline="", encoding="utf-8-sig") as output:
        writer = csv.writer(output)
        writer.writerow(["question_id", "pipeline", "mode", "correctness_0_2", "completeness_0_2", "citation_support_0_2", "notes"])
        writer.writerows((r["question_id"], r["pipeline"], r["mode"], "", "", "", "") for r in results)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
