from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

Intent = Literal["lookup", "explain", "compare", "summarize", "clarify", "out_of_scope"]
ChatStatus = Literal["answered", "needs_clarification", "insufficient_evidence", "out_of_scope", "error"]
Verification = Literal["pass", "insufficient_evidence", "not_applicable"]
Verdict = Literal["pass", "revise", "retrieve_more", "insufficient_evidence"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ImportMetadata(StrictModel):
    title: str = Field(min_length=1, max_length=300)
    publisher: str = Field(min_length=1, max_length=200)
    source_url: HttpUrl
    language: Literal["vi", "en"] = "vi"
    topic: str = Field(default="overview", min_length=1, max_length=100)
    source_updated_at: str | None = None


class SearchRequest(StrictModel):
    query: str = Field(min_length=1, max_length=4000, pattern=r"\S")
    topic: str | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class ChatRequest(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=4000, pattern=r"\S")
    pipeline: Literal["multi_agent", "baseline"] = "multi_agent"
    faq_id: str | None = Field(default=None, min_length=1, max_length=100)
    use_rules: bool = True
    mock_scenario: Literal["pass", "revise", "retrieve_more", "insufficient_evidence", "error", "always_retrieve", "invalid_citation"] = "pass"


class Route(StrictModel):
    intent: Intent
    standalone_question: str = Field(min_length=1, max_length=6000)
    needs_clarification: bool = False
    clarification: str = Field(default="", max_length=1000)
    topic_filters: list[str] = Field(default_factory=list)
    next_action: Literal["retrieve", "clarify", "stop"]


class RetrievalPlan(StrictModel):
    query: str = Field(min_length=1, max_length=6000)
    topic: str | None = None
    rewrite: bool = False


class Claim(StrictModel):
    claim_id: str
    text: str = Field(min_length=1, max_length=3000)
    evidence_ids: list[str]


class Draft(StrictModel):
    claims: list[Claim] = Field(max_length=15)
    missing_information: str = Field(default="", max_length=2000)


class Issue(StrictModel):
    claim_id: str
    reason: str
    instruction: str


class Review(StrictModel):
    verdict: Verdict
    issues: list[Issue] = Field(default_factory=list)


class Evidence(StrictModel):
    chunk_id: str
    document_id: str
    document_version: int
    title: str
    source_url: HttpUrl
    section: str
    excerpt: str
    score: float
    publisher: str
    language: str


class Citation(Evidence):
    citation_id: str


class Trace(StrictModel):
    agent: str
    action: str
    status: str
    started_at: str
    duration_ms: float
    summary: str
    llm_attempts: int = 0


class Usage(StrictModel):
    llm_attempt_count: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None


class ChatResponse(StrictModel):
    request_id: str
    conversation_id: str
    mode: Literal["mock", "live"]
    pipeline: str
    answer_origin: Literal["gemini", "rule_based", "test"] = "gemini"
    status: ChatStatus
    answer_markdown: str
    citations: list[Citation] = Field(default_factory=list)
    agent_trace: list[Trace] = Field(default_factory=list)
    verification: Verification
    mock_verdict: str | None = None
    usage: Usage
    error_code: str | None = None
    review_rounds: int = 0
    standalone_question: str = ""
