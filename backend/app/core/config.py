from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


def _split_csv(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _repo_root() -> Path:
    backend_root = Path(__file__).resolve().parents[2]
    candidate = backend_root.parent
    if (candidate / "frontend").exists() and (candidate / "backend").exists():
        return candidate
    return backend_root


REPO_ROOT = _repo_root()
DATA_ROOT = Path(os.getenv("DATA_DIR", str(REPO_ROOT / "data")))
load_dotenv(REPO_ROOT / ".env", override=False)


@dataclass(slots=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "agentic-knowledge-hub")
    app_env: str = os.getenv("APP_ENV", "development")
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")
    app_port: int = int(os.getenv("APP_PORT", "8000"))
    cors_origins: list[str] = field(
        default_factory=lambda: _split_csv(
            os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173")
        )
    )

    llm_provider: str = os.getenv("LLM_PROVIDER", "qwen")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv(
        "OPENAI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
    )
    llm_model: str = os.getenv("LLM_MODEL", "qwen-plus")
    vision_model: str = os.getenv("VISION_MODEL", "qwen-vl-plus")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")
    answer_temperature: float = float(os.getenv("ANSWER_TEMPERATURE", "0.2"))
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "3.0"))

    default_permission_scope: str = os.getenv("DEFAULT_PERMISSION_SCOPE", "public")
    max_history_messages: int = int(os.getenv("MAX_HISTORY_MESSAGES", "12"))
    top_k: int = int(os.getenv("TOP_K", "6"))
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "500"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "80"))

    use_milvus: bool = os.getenv("USE_MILVUS", "false").lower() == "true"
    milvus_uri: str = os.getenv("MILVUS_URI", "http://localhost:19530")
    milvus_collection: str = os.getenv("MILVUS_COLLECTION", "enterprise_knowledge")
    use_mysql: bool = os.getenv("USE_MYSQL", "true").lower() == "true"
    use_redis: bool = os.getenv("USE_REDIS", "true").lower() == "true"

    mysql_dsn: str = os.getenv(
        "MYSQL_DSN", "mysql+pymysql://root:root@localhost:3306/knowledge_hub"
    )
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    prometheus_enabled: bool = os.getenv("PROMETHEUS_ENABLED", "true").lower() == "true"
    cache_ttl_seconds: int = int(os.getenv("CACHE_TTL_SECONDS", "600"))

    data_dir: str = str(DATA_ROOT)
    upload_dir: str = os.getenv("UPLOAD_DIR", str(DATA_ROOT / "uploads"))
    sample_dir: str = os.getenv("SAMPLE_DIR", str(DATA_ROOT / "samples"))
    index_path: str = os.getenv("INDEX_PATH", str(DATA_ROOT / "index" / "chunks.json"))
    documents_path: str = os.getenv("DOCUMENTS_PATH", str(DATA_ROOT / "index" / "documents.json"))
    sessions_path: str = os.getenv("SESSIONS_PATH", str(DATA_ROOT / "index" / "sessions.json"))
    feedback_path: str = os.getenv("FEEDBACK_PATH", str(DATA_ROOT / "index" / "feedback.json"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
