from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.core.telemetry import setup_metrics

settings = get_settings()

app = FastAPI(
    title="企业知识中台问答系统",
    description="基于多智能体 + 多模态 RAG 的企业知识问答服务",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
setup_metrics(app)


@app.get("/")
def root() -> dict:
    return {
        "name": "企业知识中台问答系统",
        "docs": "/docs",
        "health": "/api/v1/health",
        "overview": "/api/v1/system/overview",
    }
