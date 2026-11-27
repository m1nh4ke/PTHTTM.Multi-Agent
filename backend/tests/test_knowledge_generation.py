import json
from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

from app.config import Settings
from app.knowledge_generation import extract_file_text, generate_knowledge_from_file
from app.knowledge_concepts import extract_concepts
from app.main import create_app


META = dict(title="TEST-ONLY knowledge", publisher="Test fixture", source_url="https://example.org/test-only/knowledge", language="en", topic="tests")


def docx_bytes(xml=None):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr("word/document.xml", xml or '''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>Measurements</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Glucose and HbA1c test fixture.</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>''')
    return output.getvalue()


def pdf_bytes(text=True, encrypted=False):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    if text:
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 20 200 Td (Glucose test fixture.) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
    if encrypted:
        writer.encrypt("test-only-password")
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_parsers_preserve_headings_and_table_text():
    assert extract_file_text("FILE.TXT", b"\xef\xbb\xbfGlucose\r\n") == "Glucose"
    assert extract_file_text("file.md", b"# Heading\nText") == "# Heading\nText"
    assert extract_file_text("file.docx", docx_bytes()) == "## Measurements\n\nGlucose and HbA1c test fixture."
    assert "# Trang 1" in extract_file_text("file.pdf", pdf_bytes())
    assert "Glucose test fixture." in extract_file_text("file.pdf", pdf_bytes())


@pytest.mark.parametrize("name,content", [
    ("file.exe", b"text"), ("file.md", b""), ("file.md", b"\xff"),
    ("file.md", b"a\x00b"), ("file.md", b"x" * 2_000_001),
    ("file.md", b"x" * 500_001), ("file.docx", b"not zip"),
    ("file.docx", docx_bytes('<!DOCTYPE x [<!ENTITY y "bad">]><x/>')),
    ("file.pdf", b"not pdf"), ("file.pdf", pdf_bytes(text=False)),
    ("file.pdf", pdf_bytes(encrypted=True)),
])
def test_invalid_files_rejected(name, content):
    with pytest.raises(ValueError):
        extract_file_text(name, content)


def test_upload_docx_pdf_and_idempotency(client):
    for filename, content in [("file.docx", docx_bytes()), ("file.pdf", pdf_bytes())]:
        response = client.post("/api/knowledge/generate", files={"file": (filename, content)}, data={"metadata": json.dumps(META)})
        assert response.status_code == 200, response.text
        doc = response.json()
        assert doc["status"] == "ready" and doc["input_format"] == "." + filename.split(".")[-1]
        assert "local_path" not in doc
        repeated = client.post("/api/knowledge/generate", files={"file": (filename, content)}, data={"metadata": json.dumps(META)})
        assert repeated.json()["unchanged"]
        assert client.post("/api/search", json={"query": "glucose"}).json()["evidence"]
    assert len(client.get("/api/documents").json()) == 1


def test_standalone_generator(tmp_path):
    path = tmp_path / "input.docx"
    path.write_bytes(docx_bytes())
    cfg = Settings(_env_file=None, app_mode="mock", embedding_backend="lexical_mock", knowledge_backend="local_test", data_dir=tmp_path / "data")
    result = generate_knowledge_from_file(path, META, settings=cfg)
    assert result["status"] == "ready" and result["input_format"] == ".docx"
    assert generate_knowledge_from_file(path, META, settings=cfg)["unchanged"]


def test_concepts_are_literal_mentions():
    concepts = {item["id"] for item in extract_concepts("HbA1c, huyết áp, tiểu đường tuýp 2 và BMI")}
    assert {"a1c", "blood_pressure", "type2", "bmi"} <= concepts
    assert not extract_concepts("biomedical algorithm")


def test_missing_neo4j_is_503_without_fallback(tmp_path):
    cfg = Settings(_env_file=None, app_mode="mock", embedding_backend="lexical_mock", knowledge_backend="neo4j", neo4j_uri="", neo4j_password="", data_dir=tmp_path)
    with TestClient(create_app(cfg), raise_server_exceptions=False) as client:
        assert client.get("/api/health/live").status_code == 200
        for route in ["/api/documents", "/api/health/ready", "/api/knowledge/stats", "/api/faqs"]:
            assert client.get(route).status_code == 503
        assert client.post("/api/search", json={"query": "HbA1c"}).status_code == 503
        conversation = client.post("/api/conversations").json()
        response = client.post("/api/chat", json={"conversation_id": conversation["id"], "message": "Explain glucose test fixture", "use_rules": False})
        assert response.status_code == 503, response.text
