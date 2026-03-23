from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings


EDITABLE_FIELDS: dict[str, str] = {
    "llm_provider": "LLM_PROVIDER",
    "openai_api_key": "OPENAI_API_KEY",
    "openai_base_url": "OPENAI_BASE_URL",
    "llm_model": "LLM_MODEL",
    "vision_model": "VISION_MODEL",
    "embedding_model": "EMBEDDING_MODEL",
    "llm_timeout_seconds": "LLM_TIMEOUT_SECONDS",
    "default_permission_scope": "DEFAULT_PERMISSION_SCOPE",
    "max_history_messages": "MAX_HISTORY_MESSAGES",
    "top_k": "TOP_K",
    "chunk_size": "CHUNK_SIZE",
    "chunk_overlap": "CHUNK_OVERLAP",
    "answer_temperature": "ANSWER_TEMPERATURE",
    "retrieval_candidate_multiplier": "RETRIEVAL_CANDIDATE_MULTIPLIER",
    "retrieval_vector_weight": "RETRIEVAL_VECTOR_WEIGHT",
    "retrieval_keyword_weight": "RETRIEVAL_KEYWORD_WEIGHT",
}


class RuntimeConfigService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.path = Path(self.settings.runtime_settings_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load_overrides(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {}
        return payload if isinstance(payload, dict) else {}

    def current(self) -> dict[str, Any]:
        settings = get_settings()
        overrides = self.load_overrides()
        result: dict[str, Any] = {}
        for field_name, env_name in EDITABLE_FIELDS.items():
            result[field_name] = getattr(settings, field_name)
            result[f"{field_name}_overridden"] = env_name in overrides
        return result

    def update(self, values: dict[str, Any]) -> dict[str, Any]:
        overrides = self.load_overrides()
        for field_name, value in values.items():
            env_name = EDITABLE_FIELDS[field_name]
            overrides[env_name] = value
        self.path.write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding="utf-8")
        return overrides
