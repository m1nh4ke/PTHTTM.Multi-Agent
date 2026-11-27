"""Generate source-backed knowledge from files; no Gemini call or inferred facts."""
import re
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

MAX_EXTRACTED_CHARACTERS = 500_000
SUPPORTED_SUFFIXES = {".txt", ".md", ".pdf", ".docx"}


def extract_file_text(filename: str, content: bytes, max_bytes: int = 2_000_000) -> str:
    suffix = Path(filename).suffix.casefold()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError("Chỉ hỗ trợ .txt, .md, .pdf hoặc .docx.")
    if not content or len(content) > max_bytes:
        raise ValueError("File rỗng hoặc vượt giới hạn 2 MB.")
    if suffix in {".txt", ".md"}:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("File văn bản phải dùng UTF-8.") from None
    elif suffix == ".docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                if len(archive.infolist()) > 2000 or sum(i.file_size for i in archive.infolist()) > 20_000_000:
                    raise ValueError("DOCX vượt giới hạn dữ liệu giải nén.")
                xml = archive.read("word/document.xml")
            if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
                raise ValueError("DOCX có khai báo XML không được hỗ trợ.")
            root = ElementTree.fromstring(xml)
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            lines = []
            for paragraph in root.findall(".//w:p", ns):
                value = "".join(node.text or "" for node in paragraph.findall(".//w:t", ns)).strip()
                if not value:
                    continue
                style = paragraph.find("w:pPr/w:pStyle", ns)
                name = style.get("{" + ns["w"] + "}val", "") if style is not None else ""
                heading = re.fullmatch(r"Heading([1-6])", name, re.I)
                lines.append(("#" * int(heading.group(1)) + " " if heading else "") + value)
            text = "\n\n".join(lines)
        except (BadZipFile, KeyError, ElementTree.ParseError):
            raise ValueError("Không đọc được DOCX; cần file Word hợp lệ.") from None
    else:
        try:
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise ValueError("PDF được mã hóa; cần file không đặt mật khẩu.")
            if len(reader.pages) > 200:
                raise ValueError("PDF vượt giới hạn 200 trang.")
            lines = []
            size = 0
            for number, page in enumerate(reader.pages, 1):
                value = (page.extract_text() or "").strip()
                size += len(value)
                if size > MAX_EXTRACTED_CHARACTERS:
                    raise ValueError("Văn bản trích xuất vượt giới hạn 500.000 ký tự.")
                if value:
                    lines.append(f"# Trang {number}\n\n{value}")
            text = "\n\n".join(lines)
            if not text.strip():
                raise ValueError("PDF không có văn bản đọc được; cần OCR trước khi tạo knowledge.")
        except ValueError:
            raise
        except ImportError:
            raise ValueError("Chưa cài thư viện pypdf để đọc PDF.") from None
        except Exception:
            raise ValueError("Không đọc được PDF; cần file PDF văn bản hợp lệ.") from None
    text = text.replace("\r\n", "\n").strip()
    if not text or "\x00" in text or len(text) > MAX_EXTRACTED_CHARACTERS:
        raise ValueError("Văn bản rỗng, không hợp lệ hoặc vượt giới hạn 500.000 ký tự.")
    return text


def generate_knowledge_from_file(file_path, metadata, *, settings=None, force=False):
    """Parse, chunk, embed and persist a file. Metadata identifies the original source.

    This standalone utility never constructs a Gemini provider.
    """
    from app.config import Settings
    from app.ingestion import Ingestor
    from app.repositories import build_repository
    from app.retrieval import KnowledgeSearch
    from app.schemas import ImportMetadata
    cfg = settings or Settings(app_mode="mock")  # KB operations only, no LLM provider.
    meta = metadata if isinstance(metadata, ImportMetadata) else ImportMetadata.model_validate(metadata)
    path = Path(file_path)
    with path.open("rb") as stream:
        content = stream.read(cfg.max_import_bytes + 1)
    text = extract_file_text(path.name, content, cfg.max_import_bytes)
    repo = build_repository(cfg)
    try:
        search = KnowledgeSearch(cfg, repo)
        result = Ingestor(cfg, repo, search).import_text(path.stem + ".md", text.encode("utf-8"), meta, force=force)
        return {**result, "knowledge_backend": cfg.knowledge_backend, "input_format": path.suffix.lower()}
    finally:
        repo.close()


def migrate_sqlite_knowledge(settings):
    """Copy ready documents from legacy local snapshots; never delete legacy data."""
    from app.ingestion import Ingestor
    from app.repositories import Repository, build_repository
    from app.retrieval import KnowledgeSearch
    from app.schemas import ImportMetadata
    if settings.knowledge_backend != "neo4j":
        raise ValueError("Migration cần KNOWLEDGE_BACKEND=neo4j.")
    legacy = Repository(settings.data_dir)
    repo = build_repository(settings)
    results = []
    try:
        ingestor = Ingestor(settings, repo, KnowledgeSearch(settings, repo))
        for doc in legacy.documents():
            if doc["status"] != "ready" or doc["publisher"] in {"QA fixture", "Test fixture"}:
                continue
            meta = ImportMetadata(**{k: doc[k] for k in ImportMetadata.model_fields})
            path = settings.data_dir / "documents" / doc["id"] / f"v{doc['version']}.md"
            content = path.read_bytes()
            result = ingestor.import_text(path.name, content, meta)
            results.append({"id": result["id"], "title": result["title"], "status": result["status"],
                            "chunks": result["chunk_count"], "unchanged": result["unchanged"]})
        return results
    finally:
        repo.close()
