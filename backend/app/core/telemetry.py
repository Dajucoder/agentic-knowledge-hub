from __future__ import annotations

from fastapi import FastAPI

from app.core.config import get_settings


def setup_metrics(app: FastAPI) -> None:
    settings = get_settings()
    if not settings.prometheus_enabled:
        return
    try:
        from prometheus_fastapi_instrumentator import Instrumentator

        Instrumentator().instrument(app).expose(app)
    except Exception:
        return
