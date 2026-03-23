from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


def _split_csv(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _repo_root() -> Path:
    backend_root = Path(__file__).resolve().parents[2]
    candidate = backend_root.parent
    if (candidate / "frontend").exists() and (candidate / "backend").exists():
        return candidate
    return backend_root


def _resolve_path(raw: str) -> Path:
    path = Path(raw)
    if path.is_absolute():
        return path
    return (REPO_ROOT / path).resolve()


def _runtime_settings_path() -> Path:
    return _resolve_path(os.getenv("RUNTIME_SETTINGS_PATH", str(DATA_ROOT / "config" / "runtime_settings.json")))


def _load_runtime_overrides() -> dict[str, Any]:
    path = _runtime_settings_path()
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _get_raw(name: str, default: Any, overrides: dict[str, Any]) -> Any:
    if name in overrides:
        return overrides[name]
    return os.getenv(name, default)


def _get_bool(name: str, default: bool, overrides: dict[str, Any]) -> bool:
    raw = _get_raw(name, str(default).lower(), overrides)
    if isinstance(raw, bool):
        return raw
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int, overrides: dict[str, Any]) -> int:
    return int(_get_raw(name, default, overrides))


def _get_float(name: str, default: float, overrides: dict[str, Any]) -> float:
    return float(_get_raw(name, default, overrides))


REPO_ROOT = _repo_root()
load_dotenv(REPO_ROOT / ".env", override=False)
DATA_ROOT = _resolve_path(os.getenv("DATA_DIR", str(REPO_ROOT / "data")))


@dataclass(slots=True)
class Settings:
    app_name: str
    app_env: str
    app_host: str
    app_port: int
    cors_origins: list[str]
    llm_provider: str
    openai_api_key: str
    openai_base_url: str
    llm_model: str
    vision_model: str
    embedding_model: str
    embedding_dimensions: int
    embedding_batch_size: int
    embedding_normalize: bool
    embedding_encoding_format: str
    answer_temperature: float
    llm_timeout_seconds: float
    default_permission_scope: str
    max_history_messages: int
    top_k: int
    retrieval_candidate_multiplier: int
    retrieval_vector_weight: float
    retrieval_keyword_weight: float
    chunk_size: int
    chunk_overlap: int
    use_milvus: bool
    milvus_uri: str
    milvus_collection: str
    milvus_metric_type: str
    use_mysql: bool
    use_redis: bool
    mysql_dsn: str
    redis_url: str
    prometheus_enabled: bool
    cache_ttl_seconds: int
    data_dir: str
    upload_dir: str
    sample_dir: str
    index_path: str
    documents_path: str
    sessions_path: str
    feedback_path: str
    runtime_settings_path: str


def clear_settings_cache() -> None:
    get_settings.cache_clear()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    overrides = _load_runtime_overrides()
    data_dir = _resolve_path(str(_get_raw("DATA_DIR", str(DATA_ROOT), overrides)))
    return Settings(
        app_name=str(_get_raw("APP_NAME", "agentic-knowledge-hub", overrides)),
        app_env=str(_get_raw("APP_ENV", "development", overrides)),
        app_host=str(_get_raw("APP_HOST", "0.0.0.0", overrides)),
        app_port=_get_int("APP_PORT", 8000, overrides),
        cors_origins=_split_csv(str(_get_raw("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173", overrides))),
        llm_provider=str(_get_raw("LLM_PROVIDER", "qwen", overrides)),
        openai_api_key=str(_get_raw("OPENAI_API_KEY", "", overrides)),
        openai_base_url=str(
            _get_raw("OPENAI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1", overrides)
        ),
        llm_model=str(_get_raw("LLM_MODEL", "qwen-plus", overrides)),
        vision_model=str(_get_raw("VISION_MODEL", "qwen-vl-plus", overrides)),
        embedding_model=str(_get_raw("EMBEDDING_MODEL", "text-embedding-v3", overrides)),
        embedding_dimensions=_get_int("EMBEDDING_DIMENSIONS", 0, overrides),
        embedding_batch_size=_get_int("EMBEDDING_BATCH_SIZE", 16, overrides),
        embedding_normalize=_get_bool("EMBEDDING_NORMALIZE", True, overrides),
        embedding_encoding_format=str(_get_raw("EMBEDDING_ENCODING_FORMAT", "float", overrides)),
        answer_temperature=_get_float("ANSWER_TEMPERATURE", 0.2, overrides),
        llm_timeout_seconds=_get_float("LLM_TIMEOUT_SECONDS", 3.0, overrides),
        default_permission_scope=str(_get_raw("DEFAULT_PERMISSION_SCOPE", "public", overrides)),
        max_history_messages=_get_int("MAX_HISTORY_MESSAGES", 12, overrides),
        top_k=_get_int("TOP_K", 6, overrides),
        retrieval_candidate_multiplier=_get_int("RETRIEVAL_CANDIDATE_MULTIPLIER", 4, overrides),
        retrieval_vector_weight=_get_float("RETRIEVAL_VECTOR_WEIGHT", 0.7, overrides),
        retrieval_keyword_weight=_get_float("RETRIEVAL_KEYWORD_WEIGHT", 0.3, overrides),
        chunk_size=_get_int("CHUNK_SIZE", 500, overrides),
        chunk_overlap=_get_int("CHUNK_OVERLAP", 80, overrides),
        use_milvus=_get_bool("USE_MILVUS", False, overrides),
        milvus_uri=str(_get_raw("MILVUS_URI", "http://localhost:19530", overrides)),
        milvus_collection=str(_get_raw("MILVUS_COLLECTION", "enterprise_knowledge", overrides)),
        milvus_metric_type=str(_get_raw("MILVUS_METRIC_TYPE", "IP", overrides)),
        use_mysql=_get_bool("USE_MYSQL", True, overrides),
        use_redis=_get_bool("USE_REDIS", True, overrides),
        mysql_dsn=str(_get_raw("MYSQL_DSN", "mysql+pymysql://root:root@localhost:3306/knowledge_hub", overrides)),
        redis_url=str(_get_raw("REDIS_URL", "redis://localhost:6379/0", overrides)),
        prometheus_enabled=_get_bool("PROMETHEUS_ENABLED", True, overrides),
        cache_ttl_seconds=_get_int("CACHE_TTL_SECONDS", 600, overrides),
        data_dir=str(data_dir),
        upload_dir=str(_resolve_path(str(_get_raw("UPLOAD_DIR", str(data_dir / "uploads"), overrides)))),
        sample_dir=str(_resolve_path(str(_get_raw("SAMPLE_DIR", str(data_dir / "samples"), overrides)))),
        index_path=str(_resolve_path(str(_get_raw("INDEX_PATH", str(data_dir / "index" / "chunks.json"), overrides)))),
        documents_path=str(
            _resolve_path(str(_get_raw("DOCUMENTS_PATH", str(data_dir / "index" / "documents.json"), overrides)))
        ),
        sessions_path=str(
            _resolve_path(str(_get_raw("SESSIONS_PATH", str(data_dir / "index" / "sessions.json"), overrides)))
        ),
        feedback_path=str(
            _resolve_path(str(_get_raw("FEEDBACK_PATH", str(data_dir / "index" / "feedback.json"), overrides)))
        ),
        runtime_settings_path=str(_runtime_settings_path()),
    )
