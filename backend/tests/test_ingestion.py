import json

from app.ingestion import chunk_text, clean_html


def import_again(client, item, content=None):
    return client.post("/api/documents/import", files={"file": ("test.md", (content or item["content"]).encode())}, data={"metadata": json.dumps(item["metadata"])})


def test_idempotency_version_and_inactive_filter(client, imported):
    original = imported["document"]
    repeated = import_again(client, imported).json()
    assert repeated["unchanged"] and repeated["version"] == 1
    assert repeated["chunk_count"] == original["chunk_count"]
    assert len(client.get("/api/documents").json()) == 1
    assert client.post("/api/search", json={"query": "HbA1c"}).json()["evidence"]
    updated = import_again(client, imported, "# Mới\nNội dung thay thế về phòng ngừa.").json()
    assert updated["version"] == 2
    assert not client.post("/api/search", json={"query": "HbA1c"}).json()["evidence"]
    client.post(f"/api/documents/{original['id']}/deactivate")
    assert not client.post("/api/search", json={"query": "phòng ngừa"}).json()["evidence"]
    restored = client.post(f"/api/documents/{original['id']}/reindex").json()
    assert restored["status"] == "ready" and restored["version"] == 2


def test_topic_and_metadata(client, imported):
    results = client.post("/api/search", json={"query": "HbA1c", "topic": "tests"}).json()["evidence"]
    assert results and results[0]["publisher"] == "Test fixture"
    assert results[0]["document_id"] == imported["document"]["id"]
    assert not client.post("/api/search", json={"query": "HbA1c", "topic": "prevention"}).json()["evidence"]


def test_failed_index_not_searchable(client, imported, monkeypatch):
    def fail(_):
        raise RuntimeError("test")
    monkeypatch.setattr(client.app.state.search, "index", fail)
    result = import_again(client, imported, "# HbA1c\nPhiên bản mới không lập chỉ mục được.")
    assert result.status_code == 500
    assert client.get("/api/documents").json()[0]["status"] == "failed"
    assert not client.post("/api/search", json={"query": "HbA1c"}).json()["evidence"]


def test_embedding_fingerprint_requires_reindex(client, imported):
    client.app.state.search.fingerprint = "different-revision"
    assert not client.post("/api/search", json={"query": "HbA1c"}).json()["evidence"]
    client.post(f"/api/documents/{imported['document']['id']}/reindex")
    assert client.post("/api/search", json={"query": "HbA1c"}).json()["evidence"]


def test_invalid_file_and_source_url(client, imported):
    invalid = dict(imported["metadata"], source_url="javascript:alert(1)")
    assert client.post("/api/documents/import", files={"file": ("test.md", b"test")}, data={"metadata": json.dumps(invalid)}).status_code == 422
    assert client.post("/api/documents/import", files={"file": ("test.exe", b"test")}, data={"metadata": json.dumps(imported["metadata"])}).status_code == 422
    assert client.post("/api/documents/import", files={"file": ("test.md", b"x" * 2_100_001)}, data={"metadata": json.dumps(imported["metadata"])}).status_code == 413


def test_heading_chunk_limits_and_html_cleaning():
    text = "# One\n" + "word " * 100 + "\n# Two\nlast section"
    chunks = chunk_text(text, lambda s: len(s.split()) <= 20)
    assert len(chunks) > 2 and chunks[-1][0] == "Two"
    assert all(len(part.split()) <= 20 for _, part in chunks)
    cleaned = clean_html("<main><nav>MENU</nav><h1>Title</h1><p>Evidence</p><script>bad()</script><footer>FOOT</footer></main>")
    assert "# Title" in cleaned and "Evidence" in cleaned
    assert "MENU" not in cleaned and "bad()" not in cleaned and "FOOT" not in cleaned
