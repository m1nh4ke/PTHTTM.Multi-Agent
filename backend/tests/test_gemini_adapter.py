import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from google import genai
from google.genai import errors

from app.config import Settings
from app.providers import GeminiAdapter, ProviderError
from app.schemas import Review


def build(monkeypatch, effect=None):
    generate = AsyncMock(side_effect=effect) if effect else AsyncMock(return_value=SimpleNamespace(text='{"verdict":"pass","issues":[]}', usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5)))
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(genai, "Client", lambda **kwargs: client)
    config = Settings(_env_file=None, gemini_api_key="TEST_ONLY", gemini_model="configured-model", app_mode="mock")
    return GeminiAdapter(config), generate


def test_sdk_structured_request_and_usage(monkeypatch):
    adapter, generate = build(monkeypatch)
    raw, usage = asyncio.run(adapter.generate("verifier", {"claims": []}, Review))
    assert Review.model_validate_json(raw).verdict == "pass"
    assert usage == {"input_tokens": 10, "output_tokens": 5}
    arguments = generate.call_args.kwargs
    assert arguments["model"] == "configured-model"
    assert arguments["config"].response_json_schema == Review.model_json_schema()
    assert "không đáng tin" in arguments["config"].system_instruction


def test_answerer_prompt_enforces_complete_persona_and_grounding(monkeypatch):
    from app.schemas import Draft

    generate = AsyncMock(return_value=SimpleNamespace(text='{"claims":[],"missing_information":""}', usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5)))
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(genai, "Client", lambda **kwargs: client)
    adapter = GeminiAdapter(Settings(_env_file=None, gemini_api_key="TEST_ONLY", gemini_model="configured-model", app_mode="mock"))
    asyncio.run(adapter.generate("answerer", {"question": "HbA1c là gì?", "evidence": []}, Draft))
    instruction = generate.call_args.kwargs["config"].system_instruction
    assert "ĐẦY ĐỦ" in instruction
    assert "KHÔNG tự xưng" in instruction
    assert "CHỈ sử dụng thông tin có trong evidence" in instruction


@pytest.mark.parametrize("status,code,retryable", [(401, "authentication", False), (403, "authentication", False), (429, "quota", True), (503, "upstream", True), (400, "upstream", False)])
def test_sdk_error_mapping_redacts_details(monkeypatch, status, code, retryable):
    exc = errors.APIError(status, {"error": {"message": "SECRET_DO_NOT_PRINT"}}, httpx.Response(status, headers={"Retry-After": "7"}))
    adapter, _ = build(monkeypatch, exc)
    with pytest.raises(ProviderError) as caught:
        asyncio.run(adapter.generate("verifier", {}, Review))
    assert caught.value.code == code and caught.value.retryable == retryable
    assert "SECRET_DO_NOT_PRINT" not in str(caught.value)
    if retryable:
        assert caught.value.retry_after == 7
