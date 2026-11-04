"""One real Gemini-backed request through the local API; reports no credentials."""
import json
import sys

import httpx

from app.config import ROOT


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with httpx.Client(base_url="http://127.0.0.1:8000/api", timeout=150) as client:
        cfg = client.get("/config/public").json()
        if cfg["mode"] != "live":
            raise SystemExit("This check requires the live provider.")
        catalog = client.get("/faqs").json()
        cid = client.post("/conversations").json()["id"]
        question = "Những yếu tố nào có thể làm kết quả HbA1c không đáng tin cậy?"
        response = client.post("/chat", json={"conversation_id": cid, "message": question})
        answer = response.json()
    report = {"model": cfg["model"], "retrieval": cfg["embedding_backend"],
              "faq_count": len(catalog), "available_faqs": sum(item["available"] for item in catalog),
              "http_status": response.status_code, "question": question, "response": answer}
    (ROOT / "data/live_chat_smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"model": cfg["model"], "faq_count": len(catalog), "unavailable_faqs": [x["id"] for x in catalog if not x["available"]],
        "http_status": response.status_code, "status": answer.get("status"), "error_code": answer.get("error_code"),
        "answer_origin": answer.get("answer_origin"), "verification": answer.get("verification"),
        "usage": answer.get("usage"), "citation_count": len(answer.get("citations", []))}, ensure_ascii=False, indent=2))
    if response.status_code != 200 or answer.get("status") != "answered":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
