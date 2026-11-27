import asyncio
import re
import time
from typing import Any, TypedDict, cast
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from app.providers import Budget, GeminiAdapter, MockAdapter, ProviderError, StructuredProvider, scope_violation
from app.repositories import now
from app.neo4j_store import KnowledgeUnavailable
from app.rules import RuleBasedAgent
from app.schemas import ChatResponse, ChatStatus, Citation, Draft, Issue, RetrievalPlan, Review, Route, Trace, Verification


class AgentState(TypedDict, total=False):
    request_id: str
    conversation_id: str
    user_question: str
    standalone_question: str
    intent: str
    history_summary: list[dict]
    evidence: list
    draft_claims: list
    answer_markdown: str
    verification_issues: list
    verdict: str
    review_rounds: int
    trace: list
    errors: list
    route: Route
    retrieval_rewrites: int
    llm_attempt_count: int
    token_usage: dict


class ChatEngine:
    def __init__(self, settings, repo, search, adapter=None):
        self.settings, self.repo, self.search = settings, repo, search
        self.adapter = adapter
        self.rules = RuleBasedAgent(settings, repo, search)

    async def chat(self, request):
        conversation = self.repo.conversation(request.conversation_id)
        if conversation is None:
            raise KeyError(request.conversation_id)
        if request.use_rules and request.pipeline == "multi_agent" and request.mock_scenario == "pass":
            faq = self.rules.match(request.message, request.faq_id)
            if faq is not None and (request.faq_id is not None or self.rules.resolve(faq) is not None):
                return self.rules.answer(request, faq)
        budget = Budget(self.settings.max_llm_attempts_per_chat, self.settings.chat_timeout_seconds)
        provider = StructuredProvider(self.adapter or (MockAdapter(request.mock_scenario) if self.settings.app_mode == "mock" else GeminiAdapter(self.settings)), self.settings)
        state: AgentState = dict(request_id=str(uuid4()), conversation_id=request.conversation_id, user_question=request.message,
            standalone_question=request.message, history_summary=[{"question": t["question"][:1600], "standalone_question": t["response"].get("standalone_question", "")[:1600]}
            for t in conversation["turns"] if self.settings.app_mode == "mock" or t["response"].get("mode") == "live" or t["response"].get("answer_origin") == "rule_based"][-6:], evidence=[], draft_claims=[], answer_markdown="", verification_issues=[],
            verdict="not_applicable", review_rounds=0, trace=[], errors=[], retrieval_rewrites=0,
            llm_attempt_count=0, token_usage=budget.usage.model_dump())

        async def traced(agent, action, operation):
            started, stamp, count = time.monotonic(), now(), budget.usage.llm_attempt_count
            status = "completed"
            summary = action
            try:
                value = await operation()
                if isinstance(value, dict):
                    if "verdict" in value:
                        summary = "Kết quả: " + value["verdict"]
                        if value.get("verification_issues"):
                            summary += "; " + "; ".join(i["reason"][:180] for i in value["verification_issues"][:3])
                    elif "evidence" in value:
                        summary = f"Tìm được {len(value['evidence'])} đoạn; số lần viết lại truy vấn: {value['retrieval_rewrites']}"
                    elif "route" in value:
                        summary = f"Intent: {value['route'].intent}; chuyển bước: {value['route'].next_action}"
                    elif "draft_claims" in value:
                        summary = f"Tạo {len(value['draft_claims'])} claim; chưa coi là đã kiểm chứng."
                return value
            except asyncio.CancelledError:
                status = "cancelled"
                raise
            except Exception:
                status = "error"
                raise
            finally:
                state["llm_attempt_count"] = budget.usage.llm_attempt_count
                state["token_usage"] = budget.usage.model_dump()
                state["trace"].append(Trace(agent=agent, action=action, status=status, started_at=stamp,
                    duration_ms=round((time.monotonic()-started)*1000, 2), summary=f"{summary}: {status}",
                    llm_attempts=budget.usage.llm_attempt_count-count))

        async def coordinator(s):
            if scope_violation(s["user_question"]):
                route = Route(intent="out_of_scope", standalone_question=s["user_question"], next_action="stop")
            else:
                route = await provider.generate_structured("coordinator", {"question": s["user_question"], "history": s["history_summary"]}, Route, budget)
            return {"route": route, "standalone_question": route.standalone_question, "intent": route.intent}

        async def retriever(s):
            rewrite = s["review_rounds"] > 0 and s["retrieval_rewrites"] == 0
            if s["review_rounds"] and not rewrite:
                return {"verdict": "insufficient_evidence"}
            available_topics = {d["topic"] for d in self.repo.documents() if d["status"] == "ready" and d["embedding_fingerprint"] == self.search.fingerprint}
            plan = await provider.generate_structured("retriever", {"question": s["standalone_question"], "issues": s["verification_issues"], "rewrite": rewrite,
                "available_topics": sorted(available_topics)}, RetrievalPlan, budget)
            allowed_topics = set(s["route"].topic_filters) & available_topics
            topic = plan.topic if plan.topic in available_topics and (not allowed_topics or plan.topic in allowed_topics) else None
            found = await asyncio.to_thread(self.search.search, plan.query, topic)
            rewrite_count = s["retrieval_rewrites"] + int(rewrite)
            if not found and rewrite_count == 0:
                plan = await provider.generate_structured("retriever", {"question": s["standalone_question"],
                    "issues": [{"reason": "Không có đoạn phù hợp trong lần tra cứu đầu; mở rộng chủ đề."}], "rewrite": True,
                    "available_topics": sorted(available_topics)}, RetrievalPlan, budget)
                found = await asyncio.to_thread(self.search.search, plan.query, None)
                rewrite_count = 1
            evidence = {e.chunk_id: e for e in s["evidence"]}
            evidence.update({e.chunk_id: e for e in found})
            return {"evidence": list(evidence.values()), "retrieval_rewrites": rewrite_count}

        async def answerer(s):
            draft = await provider.generate_structured("answerer", {"question": s["standalone_question"],
                "evidence": [e.model_dump(mode="json") for e in s["evidence"]], "issues": s["verification_issues"]}, Draft, budget)
            return {"draft_claims": draft.claims, "answer_markdown": draft.missing_information}

        def invalid_issues(s):
            valid = {e.chunk_id for e in s["evidence"]}
            return [Issue(claim_id=c.claim_id, reason="Claim không có nguồn hoặc citation không thuộc evidence.", instruction="Sửa hoặc bỏ claim không được hỗ trợ.")
                    for c in s["draft_claims"] if not c.evidence_ids or not set(c.evidence_ids) <= valid]

        async def verifier(s):
            invalid = invalid_issues(s)
            if invalid:
                return {"verdict": "revise", "verification_issues": [i.model_dump() for i in invalid]}
            review = await provider.generate_structured("verifier", {"question": s["standalone_question"],
                "claims": [c.model_dump() for c in s["draft_claims"]], "draft": s["answer_markdown"],
                "evidence": [e.model_dump(mode="json") for e in s["evidence"]], "review_rounds": s["review_rounds"]}, Review, budget)
            # Validate again after model verdict. Empty drafts can never pass.
            verdict = review.verdict if s["draft_claims"] and not invalid_issues(s) else "insufficient_evidence"
            return {"verdict": verdict, "verification_issues": [i.model_dump() for i in review.issues]}

        def after_route(s):
            if s["route"].needs_clarification or s["route"].next_action == "clarify":
                return END
            return "retriever" if s["route"].next_action == "retrieve" else END

        def after_retrieval(s):
            return "answerer" if s["evidence"] and s["verdict"] != "insufficient_evidence" else END

        def after_review(s):
            if s["verdict"] in ("pass", "insufficient_evidence"):
                return END
            if s["review_rounds"] >= self.settings.max_review_rounds:
                return END
            if s["verdict"] == "retrieve_more" and s["retrieval_rewrites"] >= 1:
                return END
            return "review_round"

        def wrap(role, action, operation):
            async def node(s):
                result = await traced(role, action, lambda: operation(s))
                state.update(cast(AgentState, result))
                return result
            return node

        graph = StateGraph(AgentState)
        graph.add_node("coordinator", wrap("điều phối", "phân loại và viết lại câu hỏi", coordinator))
        graph.add_node("retriever", wrap("tra cứu", "search_knowledge_base", retriever))
        graph.add_node("answerer", wrap("hỏi đáp", "tạo claim có nguồn", answerer))
        graph.add_node("verifier", wrap("kiểm chứng", "đối chiếu claim và evidence", verifier))
        graph.add_node("review_round", lambda s: {"review_rounds": s["review_rounds"] + 1})
        graph.add_edge(START, "coordinator")
        graph.add_conditional_edges("coordinator", after_route)
        graph.add_conditional_edges("retriever", after_retrieval)
        graph.add_edge("answerer", END if request.pipeline == "baseline" else "verifier")
        graph.add_conditional_edges("verifier", after_review)
        graph.add_conditional_edges("review_round", lambda s: "retriever" if s["verdict"] == "retrieve_more" else "answerer")

        error = None
        try:
            if request.pipeline == "baseline":
                # Baseline: deterministic safety gate + search + a single generation, no coordinator/review calls.
                state["route"] = Route(intent="out_of_scope" if scope_violation(request.message) else "explain",
                    standalone_question=request.message, next_action="stop" if scope_violation(request.message) else "retrieve")
                if state["route"].next_action == "retrieve":
                    state["evidence"] = await asyncio.wait_for(traced("tra cứu", "search_knowledge_base", lambda: asyncio.to_thread(self.search.search, request.message)), budget.remaining)
                    if state["evidence"]:
                        state.update(await asyncio.wait_for(traced("hỏi đáp", "baseline sinh claim", lambda: answerer(state)), budget.remaining))
                        state["verdict"] = "pass" if state["draft_claims"] and not invalid_issues(state) else "insufficient_evidence"
            else:
                result = await asyncio.wait_for(graph.compile().ainvoke(state, {"recursion_limit": 32}), budget.remaining)
                state.update(cast(AgentState, result))
        except asyncio.TimeoutError:
            error = ProviderError("chat_timeout", "Lượt hỏi đáp đã hết thời gian. Bạn có thể thử lại.")
        except KnowledgeUnavailable:
            raise
        except ProviderError as exc:
            error = exc
        except Exception:
            error = ProviderError("internal", "Không xử lý được yêu cầu. Hãy kiểm tra cấu hình và thử lại.")
        finally:
            if isinstance(provider.adapter, GeminiAdapter):
                await provider.adapter.client.aio.aclose()
                provider.adapter.client.close()

        citations = []
        status: ChatStatus
        verification: Verification
        route = state.get("route")
        if error:
            state["errors"].append({"code": error.code, "message": error.message})
            status, answer, verification = "error", error.message, "not_applicable"
        elif route and (route.needs_clarification or route.next_action == "clarify"):
            status, answer, verification = "needs_clarification", route.clarification or "Bạn có thể nêu rõ khái niệm muốn hỏi?", "not_applicable"
        elif route and route.next_action == "stop":
            status, answer, verification = "out_of_scope", "Gluco hỗ trợ tìm hiểu kiến thức về tiểu đường. Với chẩn đoán hoặc thay đổi thuốc cá nhân, hãy trao đổi với bác sĩ điều trị.", "not_applicable"
        elif state["verdict"] == "pass" and state["draft_claims"] and not invalid_issues(state):
            status = "answered"
            verification = "pass" if self.settings.app_mode == "live" and request.pipeline != "baseline" else "not_applicable"
            by_id = {e.chunk_id: e for e in state["evidence"]}
            used = list(dict.fromkeys(eid for c in state["draft_claims"] for eid in c.evidence_ids))
            mapping = {eid: f"S{i+1}" for i, eid in enumerate(used)}
            citations = [Citation(**by_id[eid].model_dump(), citation_id=mapping[eid]) for eid in used]
            answer = "\n\n".join(c.text + " " + " ".join(f"[{mapping[eid]}](#source-{mapping[eid]})" for eid in c.evidence_ids) for c in state["draft_claims"])
            if state["answer_markdown"]:
                answer += "\n\nPhần còn thiếu: " + state["answer_markdown"]
        else:
            status, answer, verification = "insufficient_evidence", "Chưa đủ bằng chứng đã kiểm tra để trả lời. Hãy bổ sung tài liệu hoặc làm rõ câu hỏi.", "insufficient_evidence"
        if self.settings.app_mode == "mock":
            answer = "**MOCK — mô phỏng luồng, không phải câu trả lời của Gemini.**\n\n" + answer
        response = ChatResponse(request_id=state["request_id"], conversation_id=request.conversation_id, mode=self.settings.app_mode,
            pipeline=request.pipeline, answer_origin="test" if self.settings.app_mode == "mock" else "gemini", status=status, answer_markdown=answer, citations=citations, agent_trace=state["trace"],
            verification=verification, mock_verdict=state["verdict"] if self.settings.app_mode == "mock" else None,
            usage=budget.usage, error_code=error.code if error else None, review_rounds=state["review_rounds"],
            standalone_question=state["standalone_question"])
        self.repo.save_turn(request.message, response)
        return response
