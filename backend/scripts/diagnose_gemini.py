"""Minimal live structured-output diagnosis, with a redacted error message only."""
import json
import re
import sys

from google import genai
from google.genai import errors, types

from app.config import Settings
from app.providers import BOUNDARY, PROMPTS
from app.schemas import Route


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = Settings()
    secret = cfg.gemini_api_key.get_secret_value()
    client = genai.Client(api_key=secret, http_options=types.HttpOptions(timeout=30000, retry_options=types.HttpRetryOptions(attempts=1)))
    report = {"model": cfg.gemini_model}
    try:
        response = client.models.generate_content(model=cfg.gemini_model,
            contents=json.dumps({"question": "Giải thích vai trò của insulin trong cơ thể.", "history": []}),
            config=types.GenerateContentConfig(system_instruction=PROMPTS["coordinator"]+BOUNDARY, response_mime_type="application/json", response_json_schema=Route.model_json_schema(), max_output_tokens=1200))
        report.update(status="ok", schema_valid=Route.model_validate_json(response.text).intent)
    except errors.APIError as exc:
        message = str(exc.message).replace(secret, "[redacted]")
        message = re.sub(r"AIza[A-Za-z0-9_-]+", "[redacted]", message)
        report.update(status="error", code=exc.code, message=message[:1200])
    finally:
        client.close()
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
