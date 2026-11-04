"""Real CPU embedding + Chroma check, isolated from the default demo DB. No LLM calls."""
import json
import sys
import time
from pathlib import Path

from app.config import Settings
from app.ingestion import Ingestor
from app.repositories import Repository
from app.retrieval import KnowledgeSearch
from app.schemas import ImportMetadata


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    base = Settings()
    checks = json.loads((base.data_dir / "external_checks.json").read_text(encoding="utf-8"))
    revision = checks["embedding"]["revision"]
    cfg = Settings(app_mode="mock", embedding_backend="semantic", embedding_revision=revision,
                   data_dir=base.data_dir / "semantic-smoke")
    started = time.monotonic()
    repo = Repository(cfg.data_dir)
    search = KnowledgeSearch(cfg, repo)
    ingestor = Ingestor(cfg, repo, search)
    originals = Repository(base.data_dir).documents()
    for doc in originals:
        if doc["status"] == "ready":
            meta = ImportMetadata(**{key: doc[key] for key in ImportMetadata.model_fields})
            ingestor.import_text("source.md", Path(doc["local_path"]).read_bytes(), meta)
    queries = ["HbA1c là gì?", "What is the A1C test?", "Yếu tố nguy cơ tiểu đường type 2?", "Phòng ngừa tiểu đường bằng lối sống?"]
    results = []
    for query in queries:
        found = search.search(query)
        assert found, query
        results.append({"query": query, "top_sources": [{"title": e.title, "section": e.section, "score": e.score, "chunk_id": e.chunk_id} for e in found]})
    first = search.search("HbA1c là gì?")[0]
    ingestor.deactivate(first.document_id)
    assert all(e.document_id != first.document_id for e in search.search("HbA1c là gì?"))
    ingestor.reindex(first.document_id)
    count = len(repo.active_chunks(search.fingerprint))
    # Idempotent rebuild uses the same chunk IDs in SQLite and Chroma.
    ingestor.reindex(first.document_id)
    assert len(repo.active_chunks(search.fingerprint)) == count
    report = {"mode": "mock", "llm_tested": False, "retrieval": "semantic", "model": cfg.embedding_model,
              "revision": revision, "dimension": search.dimension, "max_sequence_length": search.model.max_seq_length,
              "parameter_bytes": sum(p.numel() * p.element_size() for p in search.model.parameters()),
              "documents": len(repo.documents()), "active_chunks": count, "seconds": round(time.monotonic()-started, 2),
              "inactive_filter": "passed", "reindex_idempotency": "passed", "queries": results,
              "quality_evaluation": "smoke_only_not_recall_or_medical_accuracy"}
    (base.data_dir / "semantic_smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
