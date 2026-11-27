"""Real Neo4j and CPU embeddings; no Gemini calls. Isolated write checks."""
import argparse
import json
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.config import ROOT, Settings
from app.ingestion import Ingestor
from app.repositories import build_repository
from app.retrieval import KnowledgeSearch
from app.rules import RuleBasedAgent
from app.schemas import ImportMetadata


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=ROOT)
    parser.add_argument("--write-check", action="store_true")
    args = parser.parse_args()
    project = args.project_root.resolve()
    from dotenv import dotenv_values
    values = dotenv_values(project / ".env")
    data = Path(values.get("DATA_DIR") or "data")
    cache = Path(values.get("EMBEDDING_CACHE_DIR") or "data/models")
    cfg = Settings(_env_file=project / ".env", app_mode="mock", knowledge_backend="neo4j", embedding_backend="semantic",
                   data_dir=data if data.is_absolute() else project / data,
                   embedding_cache_dir=cache if cache.is_absolute() else project / cache)
    started = time.monotonic()
    repo = build_repository(cfg)
    try:
        search = KnowledgeSearch(cfg, repo)
        results = []
        for query in ["HbA1c là gì?", "What is the A1C test?", "Yếu tố nguy cơ tiểu đường type 2?", "Phòng ngừa tiểu đường bằng lối sống?"]:
            evidence = search.search(query)
            assert evidence, "Missing retrieval evidence"
            results.append({"query": query, "top_sources": [{"title": e.title, "section": e.section, "score": e.score, "chunk_id": e.chunk_id} for e in evidence]})
        assert not search.search("glucose", topic="__nonexistent_smoke_topic__")
        assert not repo.active_chunks("__wrong_fingerprint__")
        catalog = RuleBasedAgent(cfg, repo, search).catalog()
        assert len(catalog) == 10 and all(item["available"] for item in catalog)
        report = {"backend": "neo4j", "llm_called": False, "dimension": search.dimension,
                  "stats": repo.knowledge_store.stats(), "faqs_available": len(catalog),
                  "topic_filter": "passed", "fingerprint_filter": "passed", "queries": results}
        if args.write_check:
            report["write_checks"] = write_check(cfg, search)
        report["seconds"] = round(time.monotonic() - started, 2)
        (cfg.data_dir / "neo4j_smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        repo.close()


def write_check(base, search):
    namespace = "gluco_check_" + uuid4().hex
    assert namespace.startswith("gluco_check_") and namespace != base.neo4j_namespace
    with TemporaryDirectory(prefix="gluco_neo4j_") as temporary:
        cfg = base.model_copy(update={"neo4j_namespace": namespace, "data_dir": Path(temporary)})
        repo = build_repository(cfg)
        previous_repo = search.repo
        search.repo = repo
        try:
            ingestor = Ingestor(cfg, repo, search)
            meta = ImportMetadata(title="TEST-ONLY graph check", publisher="Test fixture", source_url="https://example.org/test-only/neo4j-smoke", language="en", topic="tests")
            content = b"# Measurements\nGlucose HbA1c diabetes fixture.\n# Activity\nExercise fixture, not clinical content."
            original = ingestor.generate_knowledge_from_file("fixture.md", content, meta)
            assert original["status"] == "ready" and original["version"] == 1
            assert ingestor.generate_knowledge_from_file("fixture.md", content, meta)["unchanged"]
            stats = repo.knowledge_store.stats()
            assert stats["documents"] == 1 and stats["sections"] == 2 and stats["chunks"] == 2 and stats["concepts"] >= 3
            relationships = repo.knowledge_store._read("MATCH (a {namespace:$namespace})-[r]->(b {namespace:$namespace}) RETURN type(r) AS type, count(r) AS count")
            assert {row["type"] for row in relationships} >= {"HAS_SECTION", "HAS_CHUNK", "MENTIONS", "NEXT"}
            assert search.search("glucose", topic="tests")
            updated = ingestor.generate_knowledge_from_file("fixture.md", b"# Replacement\nNutrition test fixture.", meta)
            assert updated["version"] == 2
            assert all(e.document_version == 2 for e in search.search("glucose"))
            ingestor.deactivate(original["id"])
            assert not search.search("nutrition")
            restored = ingestor.reindex(original["id"])
            assert restored["status"] == "ready" and restored["version"] == 2
            count = repo.knowledge_store.stats()["chunks"]
            ingestor.reindex(original["id"])
            assert repo.knowledge_store.stats()["chunks"] == count
            assert search.search("nutrition")
            return {name: "passed" for name in ["file_generation", "graph_relationships", "idempotency", "version_filter", "inactive_filter", "reindex"]}
        finally:
            search.repo = previous_repo
            # Remove only nodes of this run's generated namespace, never the real KB.
            repo.knowledge_store._write([("MATCH (n {namespace:$namespace}) WHERE n:GlucoDocument OR n:GlucoSection OR n:GlucoChunk OR n:GlucoConcept DETACH DELETE n", {})])
            repo.close()


if __name__ == "__main__":
    main()
