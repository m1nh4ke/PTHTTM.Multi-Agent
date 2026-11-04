import asyncio

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.providers import Budget, ProviderError, StructuredProvider, retry_after_seconds
from app.schemas import Review


class FakeAdapter:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.calls = 0

    async def generate(self, *args):
        self.calls += 1
        value = next(self.outputs)
        if isinstance(value, Exception):
            raise value
        return value, {"input_tokens": 3, "output_tokens": 2}


def settings():
    return Settings(_env_file=None, gemini_api_key="", app_mode="mock", embedding_backend="lexical_mock")


def test_live_requires_explicit_key_model_and_semantic():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_mode="live", gemini_api_key="", gemini_model="")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_mode="live", gemini_api_key="test", gemini_model="test", embedding_backend="lexical_mock")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, embedding_backend="semantic", embedding_revision="")


@pytest.mark.parametrize("first", ["invalid JSON", ProviderError("quota", "quota", True), ProviderError("network", "network", True)])
def test_retry_and_schema_repair_share_budget(first):
    adapter = FakeAdapter([first, {"verdict": "pass", "issues": []}])
    budget = Budget(2, 30)
    output = asyncio.run(StructuredProvider(adapter, settings()).generate_structured("verifier", {}, Review, budget))
    assert output.verdict == "pass" and budget.usage.llm_attempt_count == 2
    assert budget.usage.input_tokens == (6 if isinstance(first, str) else 3)


def test_authentication_never_retries_and_quota_retry_limit():
    for error, calls in [(ProviderError("authentication", "API key error"), 1), (ProviderError("quota", "quota", True), 2)]:
        adapter = FakeAdapter([error, error])
        budget = Budget(10, 30)
        with pytest.raises(ProviderError):
            asyncio.run(StructuredProvider(adapter, settings()).generate_structured("verifier", {}, Review, budget))
        assert adapter.calls == calls and budget.usage.llm_attempt_count == calls


def test_retry_after_cannot_exceed_deadline():
    adapter = FakeAdapter([ProviderError("quota", "quota", True, 300)])
    with pytest.raises(ProviderError):
        asyncio.run(StructuredProvider(adapter, settings()).generate_structured("verifier", {}, Review, Budget(10, 1)))
    assert adapter.calls == 1 and retry_after_seconds({"Retry-After": "5"}) == 5


def test_budget_prevents_schema_repair_call():
    adapter = FakeAdapter(["invalid"])
    budget = Budget(1, 30)
    with pytest.raises(ProviderError) as exc:
        asyncio.run(StructuredProvider(adapter, settings()).generate_structured("verifier", {}, Review, budget))
    assert exc.value.code == "attempt_budget" and adapter.calls == 1


def test_timeout_bounded():
    class SlowAdapter:
        async def generate(self, *args):
            await asyncio.sleep(1)
            return {}, {}
    budget = Budget(10, 0.02)
    with pytest.raises(ProviderError):
        asyncio.run(StructuredProvider(SlowAdapter(), settings()).generate_structured("verifier", {}, Review, budget))
    assert budget.usage.llm_attempt_count <= 2


def test_second_invalid_output_stops():
    budget = Budget(10, 30)
    with pytest.raises(ProviderError) as exc:
        asyncio.run(StructuredProvider(FakeAdapter(["bad", "bad"]), settings()).generate_structured("verifier", {}, Review, budget))
    assert exc.value.code == "invalid_schema" and budget.usage.llm_attempt_count == 2


def test_partial_unknown_usage_remains_unknown():
    budget = Budget(10, 30)
    budget.add_usage({})
    budget.add_usage({"input_tokens": 5, "output_tokens": 3})
    assert budget.usage.input_tokens is None and budget.usage.output_tokens is None


def test_validation_error_hides_config_secret():
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, app_mode="live", gemini_api_key="SENSITIVE_TEST_VALUE", gemini_model="")
    assert "SENSITIVE_TEST_VALUE" not in str(exc.value)
