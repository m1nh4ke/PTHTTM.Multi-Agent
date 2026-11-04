"""Read-only model discovery. Never print keys, auth headers or raw provider exceptions."""
import json
import sys

import httpx

from app.config import Settings


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings()
    report = {"date": "2026-11-04", "embedding": {}, "gemini": {}}
    try:
        result = httpx.get("https://huggingface.co/api/models/" + settings.embedding_model, timeout=30)
        result.raise_for_status()
        data = result.json()
        report["embedding"] = {"model": settings.embedding_model, "revision": data["sha"], "license": data.get("cardData", {}).get("license"), "status": "metadata_verified"}
    except Exception as exc:
        report["embedding"] = {"status": "failed", "error_type": type(exc).__name__}
    if settings.gemini_api_key.get_secret_value():
        try:
            result = httpx.get("https://generativelanguage.googleapis.com/v1beta/models", timeout=30,
                               headers={"x-goog-api-key": settings.gemini_api_key.get_secret_value()})
            if result.is_success:
                report["gemini"] = {"status": "models_listed", "models": [m["name"] for m in result.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])],
                                    "generation_tested": False, "billing_verified": False}
            else:
                report["gemini"] = {"status": "failed", "http_status": result.status_code, "generation_tested": False}
        except Exception as exc:
            report["gemini"] = {"status": "failed", "error_type": type(exc).__name__, "generation_tested": False}
    else:
        report["gemini"] = {"status": "missing_key", "generation_tested": False}
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    (settings.data_dir / "external_checks.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
