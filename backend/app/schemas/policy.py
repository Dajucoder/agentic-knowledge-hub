from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AgentTrace(BaseModel):
    agent: str
    label: str
    summary: str
    status: str = "completed"


class ChatFeedbackRequest(BaseModel):
    session_id: str
    question: str
    answer: str
    route: str
    score: int = Field(..., ge=1, le=5)
    comment: str = ""


class ChatFeedbackResponse(BaseModel):
    status: str = "recorded"
    route_avg_score: float
    feedback_count: int


class RoutePolicyStat(BaseModel):
    route: str
    avg_score: float
    feedback_count: int
    positive_rate: float


class PolicyOverview(BaseModel):
    feedback_count: int
    updated_at: datetime | None = None
    route_stats: list[RoutePolicyStat] = Field(default_factory=list)
