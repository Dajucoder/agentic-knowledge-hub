from __future__ import annotations

from pydantic import BaseModel, Field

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
