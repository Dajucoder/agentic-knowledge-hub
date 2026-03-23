from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.policy import AgentTrace


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(..., min_length=1)
    metadata: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Citation(BaseModel):
    document_id: str
    document_name: str
    chunk_id: str
    content: str
    score: float
    page: int | None = None
    source_type: str = "text"


class ChatRequest(BaseModel):
    session_id: str | None = None
    user_id: str = "demo-user"
    question: str = Field(..., min_length=1)
    permission_scope: str | None = None
    history: list[Message] = Field(default_factory=list)


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    confidence: float
    citations: list[Citation]
    route: str
    used_history: int
    cache_hit: bool = False
    warning: str = ""
    follow_up_questions: list[str] = Field(default_factory=list)
    agent_trace: list[AgentTrace] = Field(default_factory=list)


class SessionCreateRequest(BaseModel):
    user_id: str = "demo-user"
    permission_scope: str = "public"
    title: str | None = None


class SessionRecord(BaseModel):
    session_id: str
    user_id: str
    title: str = "新会话"
    permission_scope: str = "public"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    messages: list[Message]


class SessionSummary(BaseModel):
    session_id: str
    user_id: str
    title: str
    permission_scope: str
    message_count: int
    updated_at: datetime
