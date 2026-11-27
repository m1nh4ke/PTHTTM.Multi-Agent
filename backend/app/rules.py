"""Curated question/answer rules. Exact aliases only; evidence must match reviewed content."""
import json
import re
import time
from pathlib import Path
from uuid import uuid4

from pydantic import Field

from app.config import ROOT
from app.repositories import now
from app.retrieval import normalize
from app.schemas import ChatResponse, Citation, Evidence, HttpUrl, StrictModel, Trace, Usage

CATALOG_PATH = ROOT / "knowledge/faqs.json"


class Reference(StrictModel):
    source_url: HttpUrl
    section: str
    anchor: str = Field(min_length=1)
    reviewed_content_hash: str = Field(min_length=64, max_length=64)


class FAQClaim(StrictModel):
    text: str
    references: list[Reference] = Field(min_length=1)


class FAQ(StrictModel):
    id: str
    question: str
    category: str
    aliases: list[str]
    claims: list[FAQClaim] = Field(min_length=1)


def question_key(value):
    return " ".join(re.findall(r"\w+", normalize(value)))


class RuleBasedAgent:
    def __init__(self, settings, repo, search, catalog_path: Path | None = None):
        self.settings, self.repo, self.search = settings, repo, search
        path = catalog_path or CATALOG_PATH
        self.faqs = [FAQ.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]
        self.by_id = {faq.id: faq for faq in self.faqs}
        self.by_question: dict[str, FAQ] = {}
        for faq in self.faqs:
            for question in [faq.question, *faq.aliases]:
                key = question_key(question)
                if key in self.by_question and self.by_question[key].id != faq.id:
                    raise ValueError("Câu hỏi trong danh mục bị trùng quy tắc.")
                self.by_question[key] = faq

    def match(self, message, faq_id=None):
        faq = self.by_id.get(faq_id) if faq_id else self.by_question.get(question_key(message))
        if faq_id and (faq is None or question_key(message) not in {question_key(q) for q in [faq.question, *faq.aliases]}):
            raise ValueError("Câu hỏi không khớp mục hỏi đáp đã chọn.")
        return faq

    def resolve(self, faq, snapshot=None):
        rows, documents = snapshot if snapshot is not None else (
            self.repo.active_chunks(self.search.fingerprint), {d["id"]: d for d in self.repo.documents()})
        citations: list[Citation] = []
        cited: dict[str, str] = {}
        paragraphs = []
        for claim in faq.claims:
            markers = []
            for ref in claim.references:
                candidates = [r for r in rows if r["source_url"].rstrip("/") == str(ref.source_url).rstrip("/")
                              and r["section"] == ref.section and ref.anchor.casefold() in r["text"].casefold()
                              and documents[r["document_id"]]["content_hash"] == ref.reviewed_content_hash]
                if not candidates:
                    return None
                row = min(candidates, key=lambda r: r["ordinal"])
                cid = cited.get(row["id"])
                if cid is None:
                    cid = f"S{len(citations)+1}"
                    cited[row["id"]] = cid
                    citations.append(Citation(citation_id=cid, chunk_id=row["id"], document_id=row["document_id"],
                        document_version=row["document_version"], title=row["title"], source_url=row["source_url"],
                        section=row["section"], excerpt=row["text"], score=0, publisher=row["publisher"], language=row["language"]))
                markers.append(f"[{cid}](#source-{cid})")
            paragraphs.append(claim.text + " " + " ".join(dict.fromkeys(markers)))
        return {"answer_markdown": "\n\n".join(paragraphs), "citations": citations}

    def catalog(self):
        items = []
        snapshot = (self.repo.active_chunks(self.search.fingerprint), {d["id"]: d for d in self.repo.documents()})
        for faq in self.faqs:
            resolved = self.resolve(faq, snapshot)
            items.append({"id": faq.id, "question": faq.question, "category": faq.category,
                "available": resolved is not None, "answer_markdown": resolved["answer_markdown"] if resolved else "Nguồn tham khảo cho câu hỏi này đang được cập nhật.",
                "citations": resolved["citations"] if resolved else []})
        return items

    def answer(self, request, faq):
        started = time.monotonic()
        stamp = now()
        resolved = self.resolve(faq)
        response = ChatResponse(request_id=str(uuid4()), conversation_id=request.conversation_id, mode=self.settings.app_mode,
            pipeline="rule_based", answer_origin="rule_based", status="answered" if resolved else "insufficient_evidence",
            answer_markdown=resolved["answer_markdown"] if resolved else "Nguồn tham khảo cho câu hỏi này đang được cập nhật. Bạn có thể tra cứu tài liệu hoặc hỏi một câu hỏi khác.",
            citations=resolved["citations"] if resolved else [], verification="not_applicable", usage=Usage(llm_attempt_count=0, input_tokens=0, output_tokens=0),
            standalone_question=faq.question, agent_trace=[Trace(agent="rule_based", action="match_faq", status="completed",
                started_at=stamp, duration_ms=round((time.monotonic()-started)*1000, 2),
                summary="Đối chiếu câu hỏi với thư viện và kiểm tra phiên bản nguồn tham khảo.")])
        self.repo.save_turn(request.message, response)
        return response
