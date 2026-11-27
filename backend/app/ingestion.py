import hashlib
import re
from pathlib import Path
from threading import RLock

import httpx
import yaml
from bs4 import BeautifulSoup

from app.repositories import now
from app.schemas import ImportMetadata


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_text(text, fits):
    section = "Nội dung"
    buffer: list[str] = []
    chunks: list[tuple[str, str]] = []

    def flush(overlap=False):
        nonlocal buffer
        if buffer:
            chunks.append((section, " ".join(buffer)))
            buffer = buffer[-12:] if overlap else []

    for line in text.splitlines():
        if re.match(r"^#{1,6}\s", line):
            flush()
            section = line.lstrip("# ").strip()
            continue
        for word in line.split():
            if not fits(word):
                raise ValueError("Tài liệu chứa từ quá dài so với giới hạn tokenizer; cần kiểm tra nội dung.")
            if buffer and not fits(" ".join(buffer + [word])):
                flush(overlap=True)
                # Very small token windows or a single extremely long word must still make progress.
                while buffer and not fits(" ".join(buffer + [word])):
                    buffer.pop(0)
            buffer.append(word)
    flush()
    return chunks


def clean_html(html):
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("article") or soup.select_one("main") or soup.select_one("#content")
    if main is None:
        raise ValueError("Không nhận diện được nội dung chính; cần nhập file đã kiểm tra.")
    for node in main.select("script, style, nav, footer, header, form, aside, .on-this-page, .related-pages"):
        node.decompose()
    lines = []
    for element in main.find_all(["h1", "h2", "h3", "h4", "p", "li", "tr"]):
        if element.find_parent(["li", "tr"]):
            continue
        content = element.get_text(" ", strip=True)
        if content:
            prefix = "#" * int(element.name[1]) + " " if element.name.startswith("h") else ""
            lines.append(prefix + content)
    return "\n\n".join(lines)


class Ingestor:
    def __init__(self, settings, repo, search):
        self.settings, self.repo, self.search = settings, repo, search
        self.lock = RLock()

    def generate_knowledge_from_file(self, filename, content: bytes, metadata: ImportMetadata, force=False):
        from app.knowledge_generation import extract_file_text
        text = extract_file_text(filename, content, self.settings.max_import_bytes)
        result = self.import_text(Path(filename).stem + ".md", text.encode("utf-8"), metadata, force=force)
        return {**result, "knowledge_backend": self.settings.knowledge_backend, "input_format": Path(filename).suffix.lower()}

    def import_text(self, filename, content: bytes, metadata: ImportMetadata, force=False):
        if Path(filename).suffix.lower() not in {".md", ".txt"}:
            raise ValueError("Chỉ hỗ trợ file .md hoặc .txt.")
        if len(content) > self.settings.max_import_bytes:
            raise ValueError("File vượt giới hạn 2 MB.")
        text = content.decode("utf-8-sig").replace("\r\n", "\n").strip()
        if not text or "\x00" in text:
            raise ValueError("File phải có văn bản UTF-8 hợp lệ, không rỗng.")
        with self.lock:
            return self._import(text, metadata, force)

    def _import(self, text, metadata, force):
        doc_id = digest(str(metadata.source_url))[:32]
        old = self.repo.document(doc_id)
        content_hash = digest(text)
        same = old and old["content_hash"] == content_hash
        metadata_matches = old and all(old[k] == (str(v) if v is not None else None) for k, v in metadata.model_dump().items())
        if same and metadata_matches and old["status"] == "ready" and old["embedding_fingerprint"] == self.search.fingerprint and not force:
            return {**old, "unchanged": True}
        version = (old["version"] if same else old["version"] + 1) if old else 1
        doc_dir = self.settings.data_dir / "documents" / doc_id
        doc_dir.mkdir(parents=True, exist_ok=True)
        local_path = doc_dir / f"v{version}.md"
        local_path.write_text(text, encoding="utf-8")
        values = dict(metadata.model_dump(mode="json"), id=doc_id, retrieved_at=now(), content_hash=content_hash,
                      version=version, status="indexing", error=None, local_path=str(local_path),
                      embedding_fingerprint=self.search.fingerprint, chunk_count=0)
        self.repo.upsert_document(values)
        try:
            chunks = [dict(id=digest(f"{doc_id}:{version}:{self.search.fingerprint}:{ordinal}:{part}"),
                           document_id=doc_id, document_version=version, section=section, text=part, ordinal=ordinal,
                           language=metadata.language, embedding_model=self.search.model_name,
                           embedding_revision=self.search.revision, content_hash=digest(part))
                      for ordinal, (section, part) in enumerate(chunk_text(text, self.search.fits))]
            if not chunks:
                raise ValueError("Không có đoạn văn để lập chỉ mục.")
            self.search.index(chunks)
            self.repo.replace_chunks(doc_id, version, chunks, self.search.fingerprint)
        except Exception:
            self.repo.set_document_status(doc_id, "failed", "Lập chỉ mục thất bại; kiểm tra cấu hình và reindex.")
            raise
        return {**self.repo.document(doc_id), "unchanged": False}

    def reindex(self, doc_id):
        document = self.repo.document(doc_id)
        if document is None:
            raise KeyError(doc_id)
        metadata = ImportMetadata(**{key: document[key] for key in ImportMetadata.model_fields})
        path = self.settings.data_dir / "documents" / doc_id / f"v{document['version']}.md"
        return self.import_text("document.md", path.read_bytes(), metadata, force=True)

    def deactivate(self, doc_id):
        if self.repo.document(doc_id) is None:
            raise KeyError(doc_id)
        with self.lock:
            self.repo.set_document_status(doc_id, "inactive")
        return self.repo.document(doc_id)

    def fetch_manifest(self, manifest_path):
        manifest = yaml.safe_load(Path(manifest_path).read_text(encoding="utf-8"))
        allowed = {item["source_url"] for item in manifest["sources"]}
        results = []
        for source in manifest["sources"]:
            url = source["source_url"]
            try:
                # Redirects are deliberately disabled: only exact manifest URLs can be fetched.
                if url not in allowed or not url.startswith(("https://www.cdc.gov/diabetes/", "https://www.niddk.nih.gov/health-information/diabetes/", "https://www.vinmec.com/vie/bai-viet/")):
                    raise ValueError("URL không thuộc allowlist.")
                if source.get("summary_file"):
                    base = Path(manifest_path).resolve().parent
                    path = (base / source["summary_file"]).resolve()
                    if not path.is_relative_to(base):
                        raise ValueError("File tóm tắt phải nằm trong thư mục manifest.")
                    with path.open("rb") as stream:
                        raw = bytearray(stream.read(self.settings.max_import_bytes + 1))
                    if len(raw) > self.settings.max_import_bytes:
                        raise ValueError("Nguồn vượt giới hạn 2 MB.")
                    text = bytes(raw).decode("utf-8-sig").strip()
                else:
                    with httpx.Client(timeout=30, follow_redirects=False) as client:
                        with client.stream("GET", url) as response:
                            response.raise_for_status()
                            raw = bytearray()
                            for part in response.iter_bytes():
                                raw.extend(part)
                                if len(raw) > self.settings.max_import_bytes:
                                    raise ValueError("Nguồn vượt giới hạn 2 MB.")
                    text = clean_html(bytes(raw).decode("utf-8"))
                if len(text) < 100:
                    raise ValueError("Nội dung quá ngắn; kiểm tra nguồn thủ công.")
                metadata = {key: value for key, value in source.items() if key != "summary_file"}
                result = self.import_text("source.md", text.encode(), ImportMetadata(**metadata))
                results.append({"source_url": url, "status": "ready", "id": result["id"], "unchanged": result["unchanged"], "chunks": result["chunk_count"]})
            except Exception as exc:
                # No raw exception text: network/provider exceptions may contain credentials or content.
                code = f"HTTP_{exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__
                results.append({"source_url": url, "status": "failed", "error": code, "fallback": "Nhập file .md/.txt cùng metadata nguồn qua UI/CLI."})
        report = self.settings.data_dir / "ingestion_report.json"
        import json
        report.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        return results
