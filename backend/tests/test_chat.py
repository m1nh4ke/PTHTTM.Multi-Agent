import json

import pytest


def ask(client, question="HbA1c là gì?", scenario="pass", cid=None, pipeline="multi_agent"):
    cid = cid or client.post("/api/conversations").json()["id"]
    return client.post("/api/chat", json={"conversation_id": cid, "message": question, "mock_scenario": scenario, "pipeline": pipeline})


@pytest.mark.parametrize("scenario,expected,rounds", [("pass", "answered", 0), ("revise", "answered", 1), ("retrieve_more", "answered", 1), ("insufficient_evidence", "insufficient_evidence", 0), ("always_retrieve", "insufficient_evidence", 1), ("invalid_citation", "insufficient_evidence", 2), ("error", "error", 0)])
def test_graph_branches_and_snapshot(client, imported, scenario, expected, rounds):
    result = ask(client, scenario=scenario)
    data = result.json()
    assert data["status"] == expected, data
    assert data["review_rounds"] == rounds
    assert data["mode"] == "mock" and "MOCK" in data["answer_markdown"]
    assert data["verification"] != "pass"
    assert data["usage"]["llm_attempt_count"] <= 10
    assert data["usage"]["input_tokens"] is None
    assert all(t["duration_ms"] >= 0 for t in data["agent_trace"])
    saved = client.get("/api/conversations/" + data["conversation_id"]).json()["turns"][-1]["response"]
    assert saved == data
    if data["citations"]:
        old_excerpt = data["citations"][0]["excerpt"]
        client.post(f"/api/documents/{imported['document']['id']}/deactivate")
        saved = client.get("/api/conversations/" + data["conversation_id"]).json()["turns"][-1]["response"]
        assert saved["citations"][0]["excerpt"] == old_excerpt
    if expected == "insufficient_evidence":
        assert not data["citations"] and "Đoạn nguồn" not in data["answer_markdown"]


def test_followup_isolation_clarification_and_scope(client, imported):
    first = ask(client).json()
    follow = ask(client, "Nó khác đường huyết lúc đói thế nào?", cid=first["conversation_id"]).json()
    assert "HbA1c" in follow["standalone_question"]
    other = ask(client, "Nó khác đường huyết lúc đói thế nào?").json()
    assert other["status"] == "needs_clarification"
    assert other["usage"]["llm_attempt_count"] == 1
    scope = ask(client, "Tôi có nên tự tăng liều thuốc không?").json()
    assert scope["status"] == "out_of_scope" and scope["usage"]["llm_attempt_count"] == 0


def test_empty_kb_and_validation(client):
    assert ask(client).json()["status"] == "insufficient_evidence"
    assert ask(client, cid="missing").status_code == 404
    assert ask(client, question="   ").status_code == 422
    assert ask(client, question="a" * 4001).status_code == 422
    assert client.get("/api/conversations/missing").status_code == 404


def test_baseline_single_generation_no_verification(client, imported):
    data = ask(client, pipeline="baseline").json()
    assert data["status"] == "answered" and data["usage"]["llm_attempt_count"] == 1
    assert data["verification"] == "not_applicable"
    assert len(data["agent_trace"]) == 2


def test_central_budget_no_draft_exposure(client, imported):
    client.app.state.settings.max_llm_attempts_per_chat = 3
    data = ask(client).json()
    assert data["status"] == "error" and data["error_code"] == "attempt_budget"
    assert data["usage"]["llm_attempt_count"] == 3
    assert not data["citations"] and "Đoạn nguồn" not in data["answer_markdown"]


def test_public_config_no_secrets(client):
    data = client.get("/api/config/public").json()
    assert not any("key" in key.lower() or "secret" in key.lower() for key in data)
    assert client.get("/api/health/ready").json()["status"] == "ready"


def test_snapshot_survives_source_update(client, imported):
    data = ask(client).json()
    client.post("/api/documents/import", files={"file": ("new.md", b"# New\nCompletely changed source")}, data={"metadata": json.dumps(imported["metadata"])})
    saved = client.get("/api/conversations/" + data["conversation_id"]).json()["turns"][-1]["response"]
    assert saved["citations"] == data["citations"]
    assert saved["citations"][0]["document_version"] == 1
