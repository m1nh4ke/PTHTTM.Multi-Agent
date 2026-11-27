from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", populate_by_name=True, hide_input_in_errors=True)
    app_env: str = "development"
    app_mode: Literal["mock", "live"] = "live"
    llm_provider: Literal["gemini"] = "gemini"
    gemini_api_key: SecretStr = Field(default=SecretStr(""), validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_GEMINI_API_KEY", "gemini_api_key"))
    gemini_model: str = ""
    embedding_backend: Literal["lexical_mock", "semantic"] = "semantic"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_revision: str = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
    embedding_cache_dir: Path | None = None
    embedding_local_files_only: bool = False
    data_dir: Path = ROOT / "data"
    prediction_model_dir: Path = ROOT / "ml/artifacts"
    knowledge_backend: Literal["neo4j", "local_test"] = "neo4j"
    neo4j_uri: str = ""
    neo4j_username: str = Field(default="neo4j", validation_alias=AliasChoices("NEO4J_USERNAME", "NEO4J_USER", "neo4j_username"))
    neo4j_password: SecretStr = SecretStr("")
    neo4j_database: str = "neo4j"
    neo4j_namespace: str = Field(default="gluco", pattern=r"^[A-Za-z0-9_-]{1,64}$")
    neo4j_timeout_seconds: float = Field(default=15, gt=0, le=60)
    top_k: int = Field(default=5, ge=1, le=20)
    max_review_rounds: int = Field(default=2, ge=0, le=2)
    max_llm_attempts_per_chat: int = Field(default=10, ge=1, le=10)
    llm_max_output_tokens: int = Field(default=1200, ge=128, le=8192)
    llm_timeout_seconds: float = Field(default=30, gt=0, le=120)
    chat_timeout_seconds: float = Field(default=120, gt=0, le=300)
    cors_origins: str = "http://localhost:8501"
    api_base_url: str = "http://127.0.0.1:8000"
    max_import_bytes: int = 2_000_000

    @model_validator(mode="after")
    def validate_live(self):
        if self.neo4j_uri and not self.neo4j_uri.startswith(("neo4j://", "neo4j+s://", "neo4j+ssc://", "bolt://", "bolt+s://", "bolt+ssc://")):
            raise ValueError("NEO4J_URI phải dùng giao thức Neo4j/Bolt hợp lệ.")
        if self.app_mode == "live" and self.knowledge_backend != "neo4j":
            raise ValueError("APP_MODE=live cần KNOWLEDGE_BACKEND=neo4j.")
        if self.app_mode == "live":
            if not self.gemini_api_key.get_secret_value() or not self.gemini_model:
                raise ValueError("APP_MODE=live cần GEMINI_API_KEY (hoặc GOOGLE_GEMINI_API_KEY) và GEMINI_MODEL.")
            if self.embedding_backend != "semantic":
                raise ValueError("APP_MODE=live cần EMBEDDING_BACKEND=semantic; không tự chuyển sang mock.")
        if self.embedding_backend == "semantic" and not self.embedding_revision:
            raise ValueError("Embedding semantic cần EMBEDDING_REVISION cố định để truy vết/reindex.")
        if not self.data_dir.is_absolute():
            self.data_dir = ROOT / self.data_dir
        if not self.prediction_model_dir.is_absolute():
            self.prediction_model_dir = ROOT / self.prediction_model_dir
        if self.embedding_cache_dir is not None and not self.embedding_cache_dir.is_absolute():
            self.embedding_cache_dir = ROOT / self.embedding_cache_dir
        return self
