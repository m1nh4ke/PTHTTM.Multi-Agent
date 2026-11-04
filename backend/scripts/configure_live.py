"""Apply the requested live setup, preserving API keys and unrelated .env settings."""
from dotenv import dotenv_values, set_key

from app.config import ROOT


def main():
    env_path = ROOT / ".env"
    existing = dotenv_values(env_path)
    if not (existing.get("GEMINI_API_KEY") or existing.get("GOOGLE_GEMINI_API_KEY")):
        raise SystemExit("A Gemini API key is required in .env; no credentials were modified.")
    updates = {"APP_MODE": "live", "GEMINI_MODEL": existing.get("GEMINI_MODEL") or "gemini-3.5-flash-lite",
               "EMBEDDING_BACKEND": "semantic",
               "EMBEDDING_MODEL": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
               "EMBEDDING_REVISION": "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"}
    cached = ROOT / "data/semantic-smoke/models"
    if cached.is_dir() and not existing.get("EMBEDDING_CACHE_DIR"):
        updates["EMBEDDING_CACHE_DIR"] = str(cached)
    if cached.is_dir() and existing.get("EMBEDDING_CACHE_DIR", str(cached)) == str(cached):
        updates["EMBEDDING_LOCAL_FILES_ONLY"] = "true"
    for name, value in updates.items():
        set_key(str(env_path), name, value)
    print("Updated live settings; API keys were preserved. Reindex the knowledge base before starting the backend.")


if __name__ == "__main__":
    main()
