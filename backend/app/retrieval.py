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
        self.model_name = settings.embedding_model if settings.embedding_backend == "semantic" else "lexical_mock"
        self.revision = settings.embedding_revision if settings.embedding_backend == "semantic" else "v1"
        self.fingerprint = hashlib.sha256(f"{self.model_name}@{self.revision}".encode()).hexdigest()[:24]
        self.dimension = None
        if settings.embedding_backend == "semantic":
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(settings.embedding_model, revision=settings.embedding_revision,
                                             device="cpu", cache_folder=str(settings.embedding_cache_dir or settings.data_dir / "models"),
                                             local_files_only=settings.embedding_local_files_only, trust_remote_code=False)
            self.dimension = self.model.get_sentence_embedding_dimension()

    def fits(self, text):
        if self.model is None:
            return len(text.split()) <= 180
        return len(self.model.tokenizer.encode(text, verbose=False)) <= self.model.max_seq_length

    def index(self, chunks):
        if not chunks:
            return
        vectors = self.model.encode([c["text"] for c in chunks], normalize_embeddings=True).tolist() if self.model is not None else [[] for c in chunks]
        if self.repo.knowledge_store is not None:
            self.repo.knowledge_store.set_embeddings(chunks, vectors, self.fingerprint)

    def search(self, query, topic=None, top_k=None):
        limit = top_k or self.settings.top_k
        if self.model is not None and self.repo.knowledge_store is not None:
            vector = self.model.encode([expanded(query)], normalize_embeddings=True).tolist()[0]
            ranked = self.repo.knowledge_store.semantic_search(vector, self.fingerprint, topic, limit)
        else:
            rows = self.repo.active_chunks(self.fingerprint, topic)
            if self.model is not None:
                vector = self.model.encode([expanded(query)], normalize_embeddings=True).tolist()[0]
                embeddings = self.model.encode([r["text"] for r in rows], normalize_embeddings=True).tolist() if rows else []
                ranked = [(row, sum(a*b for a, b in zip(vector, embedding))) for row, embedding in zip(rows, embeddings)]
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
