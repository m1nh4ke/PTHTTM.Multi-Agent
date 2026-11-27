import argparse
import json
import sys
from pathlib import Path

from app.config import ROOT, Settings
from app.ingestion import Ingestor
from app.repositories import build_repository
from app.knowledge_generation import generate_knowledge_from_file, migrate_sqlite_knowledge
from app.neo4j_store import KnowledgeUnavailable
from app.retrieval import KnowledgeSearch
from app.schemas import ImportMetadata


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Quản lý knowledge base Neo4j")
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="Tải các URL allowlist trong manifest")
    fetch.add_argument("--manifest", type=Path, default=ROOT / "knowledge/sources.yaml")
    imp = sub.add_parser("import", help="Nhập file cùng metadata JSON")
    imp.add_argument("file", type=Path)
    imp.add_argument("--metadata", type=Path, required=True)
    generate = sub.add_parser("generate-knowledge", help="Tạo knowledge từ TXT/MD/PDF/DOCX vào Neo4j")
    generate.add_argument("file", type=Path)
    generate.add_argument("--metadata", type=Path, required=True)
    generate.add_argument("--force", action="store_true")
    sub.add_parser("migrate-knowledge", help="Chuyển nguồn ready từ SQLite cũ sang Neo4j")
    sub.add_parser("neo4j-check", help="Kiểm tra kết nối, schema và thống kê Neo4j")
    export = sub.add_parser("export-graph", help="Xuất knowledge graph ra JSON, không kèm embedding hoặc bí mật")
    export.add_argument("--output", type=Path, default=ROOT / "KB_GRAPH.json")
    sub.add_parser("reindex-all", help="Lập chỉ mục lại các tài liệu đang hoạt động")
    sub.add_parser("info", help="Cấu hình retrieval và thống kê dữ liệu")
    args = parser.parse_args()
    # These are knowledge operations; a Gemini generation key is not needed.
    cfg = Settings(app_mode="mock")
    repo = None
    try:
        if args.command == "generate-knowledge":
            output = generate_knowledge_from_file(args.file, ImportMetadata.model_validate_json(
                args.metadata.read_text(encoding="utf-8")), settings=cfg, force=args.force)
        elif args.command == "migrate-knowledge":
            output = migrate_sqlite_knowledge(cfg)
        else:
            repo = build_repository(cfg)
            if args.command == "export-graph":
                from app.graph_export import export_knowledge_graph
                output = export_knowledge_graph(repo, args.output)
            elif args.command == "neo4j-check":
                if repo.knowledge_store is None:
                    raise ValueError("Cần KNOWLEDGE_BACKEND=neo4j.")
                output = repo.knowledge_store.stats()
            else:
                search = KnowledgeSearch(cfg, repo)
                ingestor = Ingestor(cfg, repo, search)
                if args.command == "fetch":
                    output = ingestor.fetch_manifest(args.manifest)
                elif args.command == "import":
                    with args.file.open("rb") as stream:
                        content = stream.read(cfg.max_import_bytes + 1)
                    output = ingestor.generate_knowledge_from_file(args.file.name, content,
                        ImportMetadata.model_validate_json(args.metadata.read_text(encoding="utf-8")))
                elif args.command == "reindex-all":
                    output = [ingestor.reindex(d["id"]) for d in repo.documents() if d["status"] != "inactive"]
                else:
                    output = {"knowledge_backend": cfg.knowledge_backend, "retrieval": cfg.embedding_backend,
                        "model": search.model_name, "revision": search.revision, "dimension": search.dimension,
                        "fingerprint": search.fingerprint, "documents": len(repo.documents()),
                        "chunks": len(repo.active_chunks(search.fingerprint))}
        print(json.dumps(output, ensure_ascii=False, indent=2, default=str))
    except KnowledgeUnavailable as exc:
        parser.exit(2, str(exc) + "\n")
    except (ValueError, OSError):
        parser.exit(2, "File hoặc metadata không hợp lệ; kiểm tra đường dẫn, định dạng và giới hạn.\n")
    finally:
        if repo is not None:
            repo.close()


if __name__ == "__main__":
    main()
