import argparse
import json
import sys
from pathlib import Path

from app.config import ROOT, Settings
from app.ingestion import Ingestor
from app.repositories import Repository
from app.retrieval import KnowledgeSearch
from app.schemas import ImportMetadata


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Quản lý knowledge base local")
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="Tải các URL allowlist trong manifest")
    fetch.add_argument("--manifest", type=Path, default=ROOT / "knowledge/sources.yaml")
    imp = sub.add_parser("import", help="Nhập file cùng metadata JSON")
    imp.add_argument("file", type=Path)
    imp.add_argument("--metadata", type=Path, required=True)
    sub.add_parser("reindex-all", help="Lập chỉ mục lại các tài liệu đang hoạt động")
    sub.add_parser("info", help="Cấu hình retrieval và thống kê dữ liệu")
    args = parser.parse_args()
    cfg = Settings()
    repo = Repository(cfg.data_dir)
    search = KnowledgeSearch(cfg, repo)
    ingestor = Ingestor(cfg, repo, search)
    if args.command == "fetch":
        output = ingestor.fetch_manifest(args.manifest)
    elif args.command == "import":
        output = ingestor.import_text(args.file.name, args.file.read_bytes(), ImportMetadata.model_validate_json(args.metadata.read_text(encoding="utf-8")))
    elif args.command == "reindex-all":
        output = [ingestor.reindex(d["id"]) for d in repo.documents() if d["status"] != "inactive"]
    else:
        output = {"mode": cfg.app_mode, "retrieval": cfg.embedding_backend, "model": search.model_name,
                  "revision": search.revision, "dimension": search.dimension, "fingerprint": search.fingerprint,
                  "documents": len(repo.documents()), "chunks": len(repo.active_chunks(search.fingerprint))}
    print(json.dumps(output, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
