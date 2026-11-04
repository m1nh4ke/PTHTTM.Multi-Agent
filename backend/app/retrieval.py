import hashlib
import math
import re
import unicodedata
from collections import Counter
from typing import Any

from app.schemas import Evidence


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d")) if unicodedata.category(c) != "Mn")


SYNONYMS = {
    "hba1c": "a1c hemoglobin", "duong huyet luc doi": "fasting plasma glucose fpg",
    "tien tieu duong": "prediabetes", "tieu duong": "diabetes", "nguy co": "risk factors",
    "phong ngua": "prevent prevention", "trieu chung": "symptoms", "loi song": "lifestyle",
    "van dong": "physical activity exercise", "xet nghiem": "test diagnosis", "type 2": "type 2",
}


def expanded(query):
    value = normalize(query)
    return value + " " + " ".join(v for k, v in SYNONYMS.items() if k in value)


class KnowledgeSearch:
    def __init__(self, settings, repo):
        self.settings, self.repo = settings, repo
        self.model: Any = None
        self.collection: Any = None
        self.model_name = settings.embedding_model if settings.embedding_backend == "semantic" else "lexical_mock"
        self.revision = settings.embedding_revision if settings.embedding_backend == "semantic" else "v1"
        self.fingerprint = hashlib.sha256(f"{self.model_name}@{self.revision}".encode()).hexdigest()[:24]
        self.dimension = None
        if settings.embedding_backend == "semantic":
            import chromadb
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(settings.embedding_model, revision=settings.embedding_revision,
                                             device="cpu", cache_folder=str(settings.embedding_cache_dir or settings.data_dir / "models"),
                                             local_files_only=settings.embedding_local_files_only, trust_remote_code=False)
            self.dimension = self.model.get_sentence_embedding_dimension()
            client = chromadb.PersistentClient(path=str(settings.data_dir / "chroma"))
            self.collection = client.get_or_create_collection(f"kb_{self.fingerprint}", embedding_function=None,
                                                             metadata={"hnsw:space": "cosine"})

    def fits(self, text):
        if self.model is None:
            return len(text.split()) <= 180
        return len(self.model.tokenizer.encode(text, verbose=False)) <= self.model.max_seq_length

    def index(self, chunks):
        if self.collection is not None and chunks:
            self.collection.upsert(ids=[c["id"] for c in chunks], documents=[c["text"] for c in chunks],
                                   embeddings=self.model.encode([c["text"] for c in chunks], normalize_embeddings=True).tolist())

    def search(self, query, topic=None, top_k=None):
        rows = self.repo.active_chunks(self.fingerprint, topic)
        if not rows:
            return []
        limit = top_k or self.settings.top_k
        if self.collection is not None:
            # Filter *before* ranking: stale vectors cannot crowd active documents out of top-k.
            result = self.collection.query(query_embeddings=self.model.encode([expanded(query)], normalize_embeddings=True).tolist(),
                                           ids=[r["id"] for r in rows], n_results=min(limit, len(rows)))
            by_id = {r["id"]: r for r in rows}
            ranked = [(by_id[cid], 1-float(dist)) for cid, dist in zip(result["ids"][0], result["distances"][0])]
        else:
            tokens = set(re.findall(r"\w+", expanded(query))) - {"la", "gi", "the", "nao", "co", "khong", "va", "toi", "cua", "a", "is", "what"}
            ranked = []
            for row in rows:
                words = Counter(re.findall(r"\w+", normalize(row["text"] + " " + row["title"])))
                score = sum(1 + math.log1p(words[t]) for t in tokens if t in words)
                if score:
                    ranked.append((row, score))
            ranked = sorted(ranked, key=lambda pair: (-pair[1], pair[0]["id"]))[:limit]
        return [Evidence(chunk_id=r["id"], document_id=r["document_id"], document_version=r["document_version"],
                         title=r["title"], source_url=r["source_url"], section=r["section"], excerpt=r["text"],
                         score=round(score, 6), publisher=r["publisher"], language=r["language"]) for r, score in ranked]
