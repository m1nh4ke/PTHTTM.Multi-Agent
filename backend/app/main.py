import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.agents import ChatEngine
from app.config import Settings
from app.ingestion import Ingestor
from app.repositories import build_repository
from app.neo4j_store import KnowledgeUnavailable
from app.retrieval import KnowledgeSearch
from app.prediction import PredictionRequest, PredictionResponse, PredictionService, PredictionUnavailable
from app.schemas import ChatRequest, ChatResponse, ImportMetadata, SearchRequest


def create_app(settings=None, adapter=None):
    try:
        cfg = settings or Settings()
    except ValidationError as exc:
        messages = [e["msg"] for e in exc.errors(include_input=False, include_context=False)]
        raise RuntimeError("Cấu hình không hợp lệ: " + "; ".join(messages)) from None

    @asynccontextmanager
    async def lifespan(application):
        repo = build_repository(cfg)
        search = KnowledgeSearch(cfg, repo)
        application.state.settings = cfg
        application.state.repo = repo
        application.state.search = search
        application.state.ingestor = Ingestor(cfg, repo, search)
        application.state.engine = ChatEngine(cfg, repo, search, adapter)
        application.state.predictor = PredictionService(cfg.prediction_model_dir)
        try:
            yield
        finally:
            repo.close()

    api = FastAPI(title="Gluco · Kiến thức tiểu đường", lifespan=lifespan)
    # Streamlit calls the backend server-to-server. CORS is only needed for optional local REST clients.
    api.add_middleware(CORSMiddleware, allow_origins=[origin.strip() for origin in cfg.cors_origins.split(",")],
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @api.middleware("http")
    async def limit_upload(request, call_next):
        if request.url.path in {"/api/documents/import", "/api/knowledge/generate"}:
            try:
                if int(request.headers.get("content-length", "0")) > 2_100_000:
                    return JSONResponse(status_code=413, content={"detail": "File vượt giới hạn 2 MB."})
            except ValueError:
                raise HTTPException(400, "Content-Length không hợp lệ.")
        return await call_next(request)

    @api.exception_handler(Exception)
    async def unhandled(request, exc):
        return JSONResponse(status_code=500, content={"detail": "Lỗi xử lý nội bộ; không thể hoàn thành thao tác."})

    @api.exception_handler(KnowledgeUnavailable)
    async def knowledge_unavailable(request, exc):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @api.get("/api/health/live")
    def live():
        return {"status": "alive"}

    @api.get("/api/health/ready")
    def ready():
        with api.state.repo.connect() as db:
            db.execute("SELECT 1")
        search = api.state.search
        if api.state.repo.knowledge_store is not None:
            api.state.repo.knowledge_store.stats()
        return {"status": "ready", "mode": api.state.settings.app_mode, "retrieval": api.state.settings.embedding_backend,
                "knowledge_backend": cfg.knowledge_backend,
                "ready_documents": sum(d["status"] == "ready" and d["embedding_fingerprint"] == search.fingerprint for d in api.state.repo.documents())}

    @api.get("/api/config/public")
    def config():
        cfg = api.state.settings
        return {"mode": cfg.app_mode, "model": cfg.gemini_model if cfg.app_mode == "live" else "deterministic-mock",
                "knowledge_backend": cfg.knowledge_backend,
                "embedding_backend": cfg.embedding_backend, "embedding_model": api.state.search.model_name,
                "embedding_revision": api.state.search.revision, "embedding_dimension": api.state.search.dimension,
                "embedding_fingerprint": api.state.search.fingerprint, "top_k": cfg.top_k,
                "max_review_rounds": cfg.max_review_rounds, "max_llm_attempts": cfg.max_llm_attempts_per_chat}

    @api.get("/api/faqs")
    def faqs():
        return api.state.engine.rules.catalog()

    @api.get("/api/predictions/model")
    def prediction_model():
        try:
            return api.state.predictor.info()
        except PredictionUnavailable as exc:
            raise HTTPException(503, str(exc)) from None

    @api.post("/api/predictions", response_model=PredictionResponse)
    def predict(request: PredictionRequest):
        try:
            return api.state.predictor.predict(request)
        except PredictionUnavailable as exc:
            raise HTTPException(503, str(exc)) from None

    @api.post("/api/search")
    def search(request: SearchRequest):
        return {"mode": api.state.settings.app_mode, "retrieval": api.state.settings.embedding_backend,
                "evidence": api.state.search.search(request.query, request.topic, request.top_k)}

    @api.post("/api/conversations", status_code=201)
    def create_conversation():
        return api.state.repo.create_conversation()

    @api.get("/api/conversations")
    def conversations(production_only: bool = False):
        return api.state.repo.conversations(production_only)

    @api.get("/api/conversations/{conversation_id}")
    def conversation(conversation_id: str, production_only: bool = False):
        result = api.state.repo.conversation(conversation_id, production_only)
        if result is None:
            raise HTTPException(404, "Không tìm thấy hội thoại.")
        return result

    @api.post("/api/chat", response_model=ChatResponse)
    async def chat(request: ChatRequest):
        if api.state.settings.app_mode == "live" and request.mock_scenario != "pass":
            raise HTTPException(422, "Kịch bản mock chỉ dùng trong APP_MODE=mock.")
        try:
            response = await api.state.engine.chat(request)
        except KeyError:
            raise HTTPException(404, "Không tìm thấy hội thoại.") from None
        except ValueError:
            raise HTTPException(422, "Câu hỏi không khớp mục hỏi đáp đã chọn.") from None
        if response.status == "error":
            status_code = {"quota": 429, "authentication": 502, "provider_timeout": 504, "chat_timeout": 504}.get(response.error_code, 502)
            return JSONResponse(status_code=status_code, content=response.model_dump(mode="json"))
        return response

    @api.get("/api/documents")
    def documents(production_only: bool = False):
        docs = api.state.repo.documents()
        if production_only:
            docs = [d for d in docs if d["publisher"] not in {"Test fixture", "QA fixture"} and "/test-only/" not in d["source_url"]]
        return [{key: value for key, value in doc.items() if key != "local_path"} for doc in docs]

    @api.get("/api/knowledge/stats")
    def knowledge_stats():
        if api.state.repo.knowledge_store is not None:
            return api.state.repo.knowledge_store.stats()
        return {"backend": "local_test", "documents": len(api.state.repo.documents())}

    @api.post("/api/knowledge/generate")
    @api.post("/api/documents/import")
    async def import_document(file: UploadFile = File(...), metadata: str = Form(...)):
        try:
            meta = ImportMetadata.model_validate_json(metadata)
            content = await file.read(api.state.settings.max_import_bytes + 1)
            result = api.state.ingestor.generate_knowledge_from_file(file.filename or "", content, meta)
            return {k: v for k, v in result.items() if k != "local_path"}
        except ValidationError:
            raise HTTPException(422, "Metadata không hợp lệ; cần tiêu đề, đơn vị phát hành và URL nguồn http/https.") from None
        except (ValueError, UnicodeDecodeError):
            raise HTTPException(422, "Không đọc được file. Cần .txt/.md UTF-8, PDF văn bản hoặc DOCX, tối đa 2 MB; kiểm tra nội dung và mật khẩu.") from None
        finally:
            await file.close()

    @api.post("/api/documents/{doc_id}/reindex")
    def reindex(doc_id: str):
        try:
            result = api.state.ingestor.reindex(doc_id)
            return {k: v for k, v in result.items() if k != "local_path"}
        except KeyError:
            raise HTTPException(404, "Không tìm thấy tài liệu.") from None

    @api.post("/api/documents/{doc_id}/deactivate")
    def deactivate(doc_id: str):
        try:
            result = api.state.ingestor.deactivate(doc_id)
            return {k: v for k, v in result.items() if k != "local_path"}
        except KeyError:
            raise HTTPException(404, "Không tìm thấy tài liệu.") from None

    return api


app = create_app()
