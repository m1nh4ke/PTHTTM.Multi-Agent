import json

import pytest

from app.rules import RuleBasedAgent


@pytest.fixture
def rule(client, imported, tmp_path):
    doc = imported["document"]
    entry = {"id": "test-faq", "question": "Câu hỏi đã biên soạn?", "category": "Kiểm thử", "aliases": ["Câu hỏi có sẵn?"],
             "claims": [{"text": "Câu trả lời cố định chỉ dùng để kiểm thử.", "references": [{"source_url": imported["metadata"]["source_url"],
                 "section": "HbA1c", "anchor": "TEST-ONLY", "reviewed_content_hash": doc["content_hash"]}]}]}
    catalog = tmp_path / "faqs.json"
    catalog.write_text(json.dumps([entry]), encoding="utf-8")
    app = client.app.state
    app.engine.rules = RuleBasedAgent(app.settings, app.repo, app.search, catalog)
    return entry


def ask(client, message="Câu hỏi đã biên soạn?", faq_id=None, cid=None):
    cid = cid or client.post("/api/conversations").json()["id"]
    return client.post("/api/chat", json={"conversation_id": cid, "message": message, "faq_id": faq_id})


def test_rules_answer_with_real_evidence_no_provider(client, rule):
    class UnavailableAdapter:
        async def generate(self, *args):
            raise AssertionError("Provider must not be called for a matched rule")
    client.app.state.engine.adapter = UnavailableAdapter()
    result = ask(client).json()
    assert result["status"] == "answered" and result["answer_origin"] == "rule_based"
    assert result["usage"]["llm_attempt_count"] == 0
    assert "MOCK" not in result["answer_markdown"] and result["citations"]
    assert result["agent_trace"][0]["agent"] == "rule_based"
    saved = client.get("/api/conversations/" + result["conversation_id"]).json()["turns"][-1]["response"]
    assert saved == result


def test_rules_alias_normalization_without_partial_match(client, rule):
    agent = client.app.state.engine.rules
    assert agent.match(" CAU HOI CO SAN!!! ").id == "test-faq"
    assert agent.match("Câu hỏi có sẵn? Tôi nên tăng liều thuốc không?") is None
    assert agent.match("Không trả lời câu hỏi đã biên soạn") is None


def test_explicit_faq_id_must_match_question(client, rule):
    assert ask(client, "Tôi nên uống thuốc gì?", "test-faq").status_code == 422
    assert ask(client, faq_id="not-found").status_code == 422


def test_inactive_source_disables_catalog_and_rule(client, rule, imported):
    before = client.get("/api/faqs").json()[0]
    assert before["available"] and before["citations"]
    client.post(f"/api/documents/{imported['document']['id']}/deactivate")
    after = client.get("/api/faqs").json()[0]
    assert not after["available"] and not after["citations"]
    result = ask(client, faq_id="test-faq").json()
    assert result["status"] == "insufficient_evidence" and not result["citations"]
    assert result["usage"]["llm_attempt_count"] == 0


def test_changed_source_requires_new_review_and_preserves_snapshot(client, rule, imported):
    original = ask(client).json()
    client.post("/api/documents/import", files={"file": ("source.md", b"# HbA1c\nTEST-ONLY changed source")},
                data={"metadata": json.dumps(imported["metadata"])})
    assert not client.get("/api/faqs").json()[0]["available"]
    current = ask(client, faq_id="test-faq").json()
    assert current["status"] == "insufficient_evidence"
    snapshot = client.get("/api/conversations/" + original["conversation_id"]).json()["turns"][0]["response"]
    assert snapshot["citations"] == original["citations"]


def test_product_history_excludes_test_provider_turns(client, rule):
    old = ask(client, "HbA1c là gì?").json()
    actual = ask(client).json()
    listing = client.get("/api/conversations?production_only=true").json()
    ids = {row["id"] for row in listing}
    assert actual["conversation_id"] in ids and old["conversation_id"] not in ids
    assert not client.get("/api/conversations/" + old["conversation_id"] + "?production_only=true").json()["turns"]
    assert client.get("/api/conversations/" + actual["conversation_id"] + "?production_only=true").json()["turns"]


def test_product_documents_excludes_test_fixtures(client, imported):
    assert client.get("/api/documents").json()
    assert not client.get("/api/documents?production_only=true").json()


def test_evaluation_can_bypass_rule_library(client, rule):
    cid = client.post("/api/conversations").json()["id"]
    data = client.post("/api/chat", json={"conversation_id": cid, "message": rule["question"], "use_rules": False}).json()
    assert data["answer_origin"] != "rule_based" and data["usage"]["llm_attempt_count"] > 0


def test_unknown_model_topic_cannot_hide_existing_evidence(client, imported):
    from app.providers import MockAdapter

    class UnknownTopicAdapter(MockAdapter):
        async def generate(self, role, payload, schema):
            if role == "retriever":
                return {"query": "HbA1c", "topic": "nonexistent_topic", "rewrite": False}, {}
            return await super().generate(role, payload, schema)

    client.app.state.engine.adapter = UnknownTopicAdapter()
    result = ask(client, "Giải thích xét nghiệm HbA1c theo nguồn.").json()
    assert result["status"] == "answered" and result["citations"]
