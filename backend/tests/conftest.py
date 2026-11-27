import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path, app_mode="mock", embedding_backend="lexical_mock", gemini_api_key="", knowledge_backend="local_test")
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def imported(client):
    # Deliberately authored fixtures. These are NOT downloaded CDC/NIDDK medical documents.
    metadata = {"title": "TEST-ONLY: Xét nghiệm", "publisher": "Test fixture", "source_url": "https://example.org/test-only/tests", "language": "vi", "topic": "tests"}
    content = "# HbA1c\nDữ liệu TEST-ONLY: HbA1c là chủ đề minh họa xét nghiệm. Không dùng fixture làm kiến thức y khoa.\n\n# Đường huyết lúc đói\nDữ liệu TEST-ONLY về glucose fasting plasma glucose."
    result = client.post("/api/documents/import", files={"file": ("fixture.md", content.encode(), "text/plain")}, data={"metadata": json.dumps(metadata)})
    assert result.status_code == 200, result.text
    return {"document": result.json(), "metadata": metadata, "content": content}
