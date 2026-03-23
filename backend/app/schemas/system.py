from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.schemas.chat import SessionSummary
from app.schemas.knowledge import KnowledgeDocument, KnowledgeStats


class SystemOverview(BaseModel):
    knowledge: KnowledgeStats
    recent_documents: list[KnowledgeDocument] = Field(default_factory=list)
    recent_sessions: list[SessionSummary] = Field(default_factory=list)
    sample_questions: list[str] = Field(default_factory=list)


class AgentDescriptor(BaseModel):
    key: str
    name: str
    responsibility: str
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)


class RuntimeSettings(BaseModel):
    llm_provider: str
    llm_provider_overridden: bool = False
    openai_api_key: str
    openai_api_key_overridden: bool = False
    openai_base_url: str
    openai_base_url_overridden: bool = False
    llm_model: str
    llm_model_overridden: bool = False
    vision_model: str
    vision_model_overridden: bool = False
    embedding_model: str
    embedding_model_overridden: bool = False
    llm_timeout_seconds: float
    llm_timeout_seconds_overridden: bool = False
    default_permission_scope: str
    default_permission_scope_overridden: bool = False
    max_history_messages: int
    max_history_messages_overridden: bool = False
    top_k: int
    top_k_overridden: bool = False
    chunk_size: int
    chunk_size_overridden: bool = False
    chunk_overlap: int
    chunk_overlap_overridden: bool = False
    answer_temperature: float
    answer_temperature_overridden: bool = False
    retrieval_candidate_multiplier: int
    retrieval_candidate_multiplier_overridden: bool = False
    retrieval_vector_weight: float
    retrieval_vector_weight_overridden: bool = False
    retrieval_keyword_weight: float
    retrieval_keyword_weight_overridden: bool = False


class RuntimeSettingsUpdate(BaseModel):
    llm_provider: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    llm_model: str | None = None
    vision_model: str | None = None
    embedding_model: str | None = None
    llm_timeout_seconds: float | None = None
    default_permission_scope: str | None = None
    max_history_messages: int | None = None
    top_k: int | None = None
    chunk_size: int | None = None
    chunk_overlap: int | None = None
    answer_temperature: float | None = None
    retrieval_candidate_multiplier: int | None = None
    retrieval_vector_weight: float | None = None
    retrieval_keyword_weight: float | None = None

    @field_validator(
        "llm_provider",
        "openai_api_key",
        "openai_base_url",
        "llm_model",
        "vision_model",
        "embedding_model",
        "default_permission_scope",
        mode="before",
    )
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        text = str(value).strip()
        return text

    @field_validator("max_history_messages")
    @classmethod
    def validate_max_history_messages(cls, value: int | None) -> int | None:
        if value is None:
            return value
        if not 1 <= value <= 50:
            raise ValueError("max_history_messages 必须在 1 到 50 之间")
        return value

    @field_validator("top_k")
    @classmethod
    def validate_top_k(cls, value: int | None) -> int | None:
        if value is None:
            return value
        if not 1 <= value <= 20:
            raise ValueError("top_k 必须在 1 到 20 之间")
        return value

    @field_validator("chunk_size")
    @classmethod
    def validate_chunk_size(cls, value: int | None) -> int | None:
        if value is None:
            return value
        if not 80 <= value <= 4000:
            raise ValueError("chunk_size 必须在 80 到 4000 之间")
        return value

    @field_validator("chunk_overlap")
    @classmethod
    def validate_chunk_overlap(cls, value: int | None) -> int | None:
        if value is None:
            return value
        if not 0 <= value <= 2000:
            raise ValueError("chunk_overlap 必须在 0 到 2000 之间")
        return value

    @field_validator("llm_timeout_seconds")
    @classmethod
    def validate_timeout(cls, value: float | None) -> float | None:
        if value is None:
            return value
        if not 1 <= value <= 300:
            raise ValueError("llm_timeout_seconds 必须在 1 到 300 之间")
        return value

    @field_validator("answer_temperature")
    @classmethod
    def validate_temperature(cls, value: float | None) -> float | None:
        if value is None:
            return value
        if not 0 <= value <= 2:
            raise ValueError("answer_temperature 必须在 0 到 2 之间")
        return value

    @field_validator("retrieval_candidate_multiplier")
    @classmethod
    def validate_candidate_multiplier(cls, value: int | None) -> int | None:
        if value is None:
            return value
        if not 1 <= value <= 20:
            raise ValueError("retrieval_candidate_multiplier 必须在 1 到 20 之间")
        return value

    @field_validator("retrieval_vector_weight", "retrieval_keyword_weight")
    @classmethod
    def validate_weight(cls, value: float | None) -> float | None:
        if value is None:
            return value
        if not 0 <= value <= 1:
            raise ValueError("检索权重必须在 0 到 1 之间")
        return value

    @field_validator("chunk_overlap")
    @classmethod
    def validate_overlap_against_chunk_size(cls, value: int | None, info) -> int | None:
        chunk_size = info.data.get("chunk_size")
        if value is None or chunk_size is None:
            return value
        if value >= chunk_size:
            raise ValueError("chunk_overlap 必须小于 chunk_size")
        return value
