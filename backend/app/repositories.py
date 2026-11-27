import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Repository:
    def __init__(self, data_dir: Path, knowledge_store=None):
        self.knowledge_store = knowledge_store
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "metadata.sqlite3"
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS schema_version(version INTEGER PRIMARY KEY);
                INSERT OR IGNORE INTO schema_version VALUES(1);
                CREATE TABLE IF NOT EXISTS documents(
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, publisher TEXT NOT NULL,
                    source_url TEXT NOT NULL UNIQUE, language TEXT NOT NULL, topic TEXT NOT NULL,
                    source_updated_at TEXT, retrieved_at TEXT NOT NULL, content_hash TEXT NOT NULL,
                    version INTEGER NOT NULL, status TEXT NOT NULL, error TEXT, local_path TEXT NOT NULL,
                    embedding_fingerprint TEXT NOT NULL, chunk_count INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS chunks(
                    id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id),
                    document_version INTEGER NOT NULL, section TEXT NOT NULL, text TEXT NOT NULL,
                    ordinal INTEGER NOT NULL, language TEXT NOT NULL, embedding_model TEXT NOT NULL,
                    embedding_revision TEXT NOT NULL, content_hash TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document_id, document_version);
                CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS turns(
                    id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id),
                    question TEXT NOT NULL, response_json TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS turns_conversation ON turns(conversation_id, created_at);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def documents(self):
        if self.knowledge_store is not None:
            return self.knowledge_store.documents()
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM documents ORDER BY title")]

    def document(self, doc_id):
        if self.knowledge_store is not None:
            return self.knowledge_store.document(doc_id)
        with self.connect() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            return dict(row) if row else None

    def active_chunks(self, fingerprint: str, topic=None):
        if self.knowledge_store is not None:
            return self.knowledge_store.active_chunks(fingerprint, topic)
        with self.connect() as db:
            return [dict(row) for row in db.execute("""
                SELECT c.*, d.title, d.publisher, d.source_url, d.topic
                FROM chunks c JOIN documents d ON c.document_id=d.id
                WHERE d.status='ready' AND c.document_version=d.version
                AND d.embedding_fingerprint=? AND (? IS NULL OR d.topic=?)
            """, (fingerprint, topic, topic))]

    def upsert_document(self, values):
        if self.knowledge_store is not None:
            return self.knowledge_store.upsert_document(values)
        with self.connect() as db:
            fields = list(values)
            db.execute(f"INSERT INTO documents({','.join(fields)}) VALUES({','.join('?' for _ in fields)}) "
                       f"ON CONFLICT(id) DO UPDATE SET {','.join(f'{f}=excluded.{f}' for f in fields if f != 'id')}", list(values.values()))

    def replace_chunks(self, doc_id, version, chunks, fingerprint):
        if self.knowledge_store is not None:
            return self.knowledge_store.replace_chunks(doc_id, version, chunks, fingerprint)
        with self.connect() as db:
            db.execute("DELETE FROM chunks WHERE document_id=? AND document_version=?", (doc_id, version))
            for chunk in chunks:
                db.execute("INSERT INTO chunks VALUES(:id,:document_id,:document_version,:section,:text,:ordinal,:language,:embedding_model,:embedding_revision,:content_hash)", chunk)
            db.execute("UPDATE documents SET status='ready', chunk_count=? WHERE id=?", (len(chunks), doc_id))

    def set_document_status(self, doc_id, status, error=None):
        if self.knowledge_store is not None:
            return self.knowledge_store.set_document_status(doc_id, status, error)
        with self.connect() as db:
            db.execute("UPDATE documents SET status=?, error=? WHERE id=?", (status, error, doc_id))

    def close(self):
        if self.knowledge_store is not None:
            self.knowledge_store.close()

    def create_conversation(self):
        item = {"id": str(uuid4()), "title": "Hội thoại mới", "created_at": now()}
        with self.connect() as db:
            db.execute("INSERT INTO conversations VALUES(:id,:title,:created_at)", item)
        return item

    def conversations(self, production_only=False):
        with self.connect() as db:
            query = "SELECT * FROM conversations c"
            if production_only:
                query += """ WHERE NOT EXISTS (SELECT 1 FROM turns t WHERE t.conversation_id=c.id)
                    OR EXISTS (SELECT 1 FROM turns t WHERE t.conversation_id=c.id
                    AND (json_extract(t.response_json, '$.mode')='live'
                         OR json_extract(t.response_json, '$.answer_origin')='rule_based'))"""
            return [dict(row) for row in db.execute(query + " ORDER BY created_at DESC")]

    def conversation(self, conversation_id, production_only=False):
        with self.connect() as db:
            row = db.execute("SELECT * FROM conversations WHERE id=?", (conversation_id,)).fetchone()
            if not row:
                return None
            item = dict(row)
            item["turns"] = [{"question": r["question"], "response": json.loads(r["response_json"]), "created_at": r["created_at"]}
                             for r in db.execute("SELECT * FROM turns WHERE conversation_id=? ORDER BY created_at, id", (conversation_id,))]
            if production_only:
                item["turns"] = [turn for turn in item["turns"] if turn["response"].get("mode") == "live" or turn["response"].get("answer_origin") == "rule_based"]
            return item

    def save_turn(self, question, response):
        with self.connect() as db:
            db.execute("INSERT INTO turns VALUES(?,?,?,?,?)", (response.request_id, response.conversation_id, question, response.model_dump_json(), now()))
            db.execute("UPDATE conversations SET title=? WHERE id=? AND title='Hội thoại mới'", (question[:80], response.conversation_id))


def build_repository(settings, driver=None):
    if settings.knowledge_backend == "neo4j":
        from app.neo4j_store import Neo4jKnowledgeStore
        return Repository(settings.data_dir, Neo4jKnowledgeStore(settings, driver))
    return Repository(settings.data_dir)
