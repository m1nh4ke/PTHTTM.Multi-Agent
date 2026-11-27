"""Authoritative knowledge storage in Neo4j. All data is namespace-scoped."""
import hashlib
import os
import threading
from typing import Any


def _driver_target(uri: str) -> tuple[str, dict[str, Any]]:
    """Use certifi's CA bundle for +s:// URIs so Windows picks up newer root CAs."""
    if not os.environ.get("SSL_CERT_FILE") and uri.startswith(("neo4j+s://", "bolt+s://")):
        import certifi
        from neo4j import TrustCustomCAs

        return uri.replace("+s://", "://", 1), {
            "encrypted": True,
            "trusted_certificates": TrustCustomCAs(certifi.where()),
        }
    return uri, {}


class KnowledgeUnavailable(RuntimeError):
    """Public error without driver details, credentials or document contents."""


ACTIVE = """
MATCH (d:GlucoDocument {namespace: $namespace})-[:HAS_CHUNK]->(c:GlucoChunk)
WHERE c.namespace = $namespace AND d.status = 'ready'
  AND c.document_version = d.version
  AND d.embedding_fingerprint = $fingerprint
  AND c.embedding_fingerprint = $fingerprint
  AND ($topic IS NULL OR d.topic = $topic)
"""
ROW = """c { .id, .document_id, .document_version, .section, .text, .ordinal,
    .language, .embedding_model, .embedding_revision, .content_hash,
    title: d.title, source_url: d.source_url, publisher: d.publisher, topic: d.topic }"""


class Neo4jKnowledgeStore:
    def __init__(self, settings, driver=None):
        self.settings = settings
        self.namespace = settings.neo4j_namespace
        self.driver: Any = driver
        self._ready = False
        self._lock = threading.Lock()

    def _ensure(self):
        if self._ready:
            return
        with self._lock:
            if self._ready:
                return
            cfg = self.settings
            if self.driver is None:
                if not cfg.neo4j_uri or not cfg.neo4j_password.get_secret_value():
                    raise KnowledgeUnavailable("Chưa cấu hình NEO4J_URI và NEO4J_PASSWORD cho knowledge base.")
                try:
                    from neo4j import GraphDatabase
                    uri, tls_options = _driver_target(cfg.neo4j_uri)
                    self.driver = GraphDatabase.driver(uri,
                        auth=(cfg.neo4j_username, cfg.neo4j_password.get_secret_value()),
                        connection_timeout=cfg.neo4j_timeout_seconds,
                        connection_acquisition_timeout=cfg.neo4j_timeout_seconds,
                        max_transaction_retry_time=cfg.neo4j_timeout_seconds,
                        **tls_options)
                except Exception:
                    raise KnowledgeUnavailable("Không khởi tạo được kết nối Neo4j; kiểm tra cấu hình và driver.") from None
            try:
                self.driver.verify_connectivity()
                with self.driver.session(database=cfg.neo4j_database) as session:
                    for label, name in [("GlucoDocument", "document"), ("GlucoChunk", "chunk"),
                                        ("GlucoSection", "section"), ("GlucoConcept", "concept")]:
                        session.run(f"CREATE CONSTRAINT gluco_{name}_identity IF NOT EXISTS "
                                    f"FOR (n:{label}) REQUIRE (n.namespace, n.id) IS UNIQUE").consume()
                self._ready = True
            except Exception:
                raise KnowledgeUnavailable("Không kết nối hoặc chuẩn bị được Neo4j; kiểm tra URI, database, quyền và mật khẩu.") from None

    def _read(self, query, **parameters):
        self._ensure()
        try:
            from neo4j import unit_of_work
            @unit_of_work(timeout=self.settings.neo4j_timeout_seconds)
            def execute(tx):
                return [record.data() for record in tx.run(query, namespace=self.namespace, **parameters)]
            with self.driver.session(database=self.settings.neo4j_database) as session:
                return session.execute_read(execute)
        except Exception:
            raise KnowledgeUnavailable("Không đọc được knowledge base Neo4j. Vui lòng kiểm tra kết nối.") from None

    def _write(self, operations):
        self._ensure()
        try:
            from neo4j import unit_of_work
            @unit_of_work(timeout=self.settings.neo4j_timeout_seconds)
            def execute(tx):
                for query, parameters in operations:
                    tx.run(query, namespace=self.namespace, **parameters).consume()
            with self.driver.session(database=self.settings.neo4j_database) as session:
                session.execute_write(execute)
        except Exception:
            raise KnowledgeUnavailable("Không ghi được knowledge base Neo4j. Thao tác chưa hoàn tất.") from None

    def close(self):
        if self.driver is not None:
            self.driver.close()

    def documents(self):
        rows = self._read("MATCH (d:GlucoDocument {namespace:$namespace}) RETURN properties(d) AS doc ORDER BY d.title")
        return [self._document(row["doc"]) for row in rows]

    @staticmethod
    def _document(values):
        return {"source_updated_at": None, "error": None, **{k: v for k, v in values.items() if k != "namespace"}}

    def document(self, doc_id):
        rows = self._read("MATCH (d:GlucoDocument {namespace:$namespace, id:$id}) RETURN properties(d) AS doc", id=doc_id)
        return self._document(rows[0]["doc"]) if rows else None

    def upsert_document(self, values):
        self._write([("MERGE (d:GlucoDocument {namespace:$namespace, id:$id}) SET d += $props",
                      {"id": values["id"], "props": values})])

    def set_document_status(self, doc_id, status, error=None):
        self._write([("MATCH (d:GlucoDocument {namespace:$namespace, id:$id}) SET d.status=$status, d.error=$error",
                      {"id": doc_id, "status": status, "error": error or ""})])

    def active_chunks(self, fingerprint, topic=None):
        return [record["row"] for record in self._read(ACTIVE + "RETURN " + ROW + " AS row ORDER BY c.ordinal, c.id",
                                                     fingerprint=fingerprint, topic=topic)]

    def set_embeddings(self, chunks, vectors, fingerprint):
        if len(chunks) != len(vectors):
            raise ValueError("Số embedding không khớp số đoạn.")
        self._write([("""UNWIND $rows AS row
            MERGE (c:GlucoChunk {namespace:$namespace, id:row.id})
            SET c += row.props, c.embedding=row.embedding, c.embedding_fingerprint=$fingerprint""",
            {"rows": [{"id": c["id"], "props": c, "embedding": vector} for c, vector in zip(chunks, vectors)],
             "fingerprint": fingerprint})])

    def replace_chunks(self, doc_id, version, chunks, fingerprint):
        from app.knowledge_concepts import extract_concepts
        rows = []
        for chunk in chunks:
            section_id = hashlib.sha256(f"{doc_id}:{version}:{chunk['section']}".encode()).hexdigest()
            rows.append({"props": chunk, "section_id": section_id, "concepts": extract_concepts(chunk["text"])})
        pairs = [{"first": a["id"], "second": b["id"]} for a, b in zip(chunks, chunks[1:])]
        common = {"doc_id": doc_id, "version": version, "ids": [c["id"] for c in chunks]}
        self._write([
            ("""MATCH (c:GlucoChunk {namespace:$namespace, document_id:$doc_id, document_version:$version})
                WHERE NOT c.id IN $ids DETACH DELETE c""", common),
            ("""UNWIND $rows AS row
                MATCH (d:GlucoDocument {namespace:$namespace, id:$doc_id})
                MERGE (c:GlucoChunk {namespace:$namespace, id:row.props.id})
                SET c += row.props, c.embedding_fingerprint=$fingerprint
                MERGE (d)-[:HAS_CHUNK]->(c)
                MERGE (s:GlucoSection {namespace:$namespace, id:row.section_id})
                SET s.title=row.props.section, s.document_id=$doc_id, s.document_version=$version
                MERGE (d)-[:HAS_SECTION]->(s) MERGE (s)-[:HAS_CHUNK]->(c)
                WITH c, row OPTIONAL MATCH (c)-[old:MENTIONS]->() DELETE old
                WITH DISTINCT c, row UNWIND row.concepts AS concept
                MERGE (k:GlucoConcept {namespace:$namespace, id:concept.id})
                SET k.name=concept.name, k.category=concept.category
                MERGE (c)-[:MENTIONS]->(k)""",
                {"doc_id": doc_id, "version": version, "rows": rows, "fingerprint": fingerprint}),
            ("""MATCH (c:GlucoChunk {namespace:$namespace, document_id:$doc_id, document_version:$version})
                OPTIONAL MATCH (c)-[old:NEXT]->() DELETE old""", {"doc_id": doc_id, "version": version}),
            ("""UNWIND $pairs AS pair
                MATCH (a:GlucoChunk {namespace:$namespace, id:pair.first}),
                      (b:GlucoChunk {namespace:$namespace, id:pair.second}) MERGE (a)-[:NEXT]->(b)""", {"pairs": pairs}),
            ("""MATCH (d:GlucoDocument {namespace:$namespace, id:$doc_id})
                SET d.status='ready', d.error='', d.chunk_count=$count""", {"doc_id": doc_id, "count": len(chunks)})])

    def semantic_search(self, vector, fingerprint, topic, limit):
        rows = self._read(ACTIVE + """
            AND c.embedding IS NOT NULL AND size(c.embedding)=size($vector)
            WITH d, c, vector.similarity.cosine(c.embedding, $vector) AS score
            WHERE score IS NOT NULL
            RETURN """ + ROW + " AS row, score ORDER BY score DESC, c.id LIMIT $limit",
            vector=vector, fingerprint=fingerprint, topic=topic, limit=limit)
        return [(record["row"], float(record["score"])) for record in rows]

    def stats(self):
        self._read("RETURN 1 AS ok")
        result = {"backend": "neo4j", "namespace": self.namespace}
        for label, key in [("GlucoDocument", "documents"), ("GlucoSection", "sections"),
                           ("GlucoChunk", "chunks"), ("GlucoConcept", "concepts")]:
            result[key] = self._read(f"MATCH (n:{label} {{namespace:$namespace}}) RETURN count(n) AS count")[0]["count"]
        return result
