from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.agents.workflow import KnowledgeWorkflow
from app.core.config import Settings, clear_settings_cache, get_settings
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    SessionCreateRequest,
    SessionRecord,
    SessionSummary,
)
from app.schemas.knowledge import (
    DocumentIngestResponse,
    KnowledgeChunkPreview,
    DocumentUpdateRequest,
    KnowledgeDocument,
    SearchRequest,
)
from app.schemas.policy import ChatFeedbackRequest, ChatFeedbackResponse, PolicyOverview
from app.schemas.system import AgentDescriptor, RuntimeSettings, RuntimeSettingsUpdate, SystemOverview
from app.services.cache import CacheService
from app.services.feedback_store import FeedbackStore
from app.services.knowledge_base import KnowledgeBaseService
from app.services.retrieval import EmbeddingService, HybridRetriever
from app.services.runtime_config import RuntimeConfigService
from app.services.session_store import SessionStore

router = APIRouter(prefix="/api/v1")

knowledge_base: KnowledgeBaseService
session_store: SessionStore
retriever: HybridRetriever
cache_service: CacheService
feedback_store: FeedbackStore
workflow: KnowledgeWorkflow
runtime_config: RuntimeConfigService


def bootstrap_runtime() -> None:
    global knowledge_base, session_store, retriever, cache_service, feedback_store, workflow, runtime_config
    clear_settings_cache()
    knowledge_base = KnowledgeBaseService()
    session_store = SessionStore()
    retriever = HybridRetriever(EmbeddingService())
    cache_service = CacheService()
    feedback_store = FeedbackStore()
    workflow = KnowledgeWorkflow(knowledge_base, feedback_store=feedback_store)
    runtime_config = RuntimeConfigService()


bootstrap_runtime()

SAMPLE_QUESTIONS = [
    "报销制度中差旅住宿标准和审批流程是什么？",
    "请对比 A 产品和 B 产品在功能与适用场景上的区别。",
    "总结运营周报里关于活跃用户增长的核心结论。",
    "新人入职后需要完成哪些系统开通步骤？",
]


@router.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict:
    return {"status": "ok", "app": settings.app_name, "env": settings.app_env}


@router.get("/system/overview", response_model=SystemOverview)
def overview(user_id: str | None = None) -> SystemOverview:
    return SystemOverview(
        knowledge=knowledge_base.stats(),
        recent_documents=knowledge_base.list_documents()[:5],
        recent_sessions=session_store.list_sessions(user_id)[:5],
        sample_questions=SAMPLE_QUESTIONS,
    )


@router.get("/system/agents", response_model=list[AgentDescriptor])
def list_agents() -> list[AgentDescriptor]:
    return [AgentDescriptor(**item) for item in workflow.describe_agents()]


@router.get("/system/runtime-config", response_model=RuntimeSettings)
def get_runtime_config() -> RuntimeSettings:
    return RuntimeSettings(**runtime_config.current())


@router.put("/system/runtime-config", response_model=RuntimeSettings)
def update_runtime_config(payload: RuntimeSettingsUpdate) -> RuntimeSettings:
    updates = payload.model_dump(exclude_none=True)
    current = runtime_config.current()
    next_chunk_size = updates.get("chunk_size", current["chunk_size"])
    next_chunk_overlap = updates.get("chunk_overlap", current["chunk_overlap"])
    if next_chunk_overlap >= next_chunk_size:
        raise HTTPException(status_code=422, detail="chunk_overlap 必须小于 chunk_size")
    runtime_config.update(updates)
    bootstrap_runtime()
    return RuntimeSettings(**runtime_config.current())


@router.get("/system/policy", response_model=PolicyOverview)
def get_policy_overview() -> PolicyOverview:
    return PolicyOverview(**feedback_store.summary())


@router.post("/knowledge/upload", response_model=DocumentIngestResponse)
async def upload_document(
    file: UploadFile = File(...),
    permission_scope: str | None = None,
    settings: Settings = Depends(get_settings),
) -> DocumentIngestResponse:
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    destination = upload_dir / file.filename
    content = await file.read()
    destination.write_bytes(content)

    document_id, chunk_count = knowledge_base.ingest_file(
        path=str(destination),
        filename=file.filename,
        permission_scope=permission_scope or settings.default_permission_scope,
    )
    return DocumentIngestResponse(document_id=document_id, filename=file.filename, chunks=chunk_count)


@router.get("/knowledge/documents", response_model=list[KnowledgeDocument])
def list_documents() -> list[KnowledgeDocument]:
    return knowledge_base.list_documents()


@router.get("/knowledge/documents/{document_id}", response_model=KnowledgeDocument)
def get_document(document_id: str) -> KnowledgeDocument:
    document = knowledge_base.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.get("/knowledge/documents/{document_id}/chunks", response_model=list[KnowledgeChunkPreview])
def get_document_chunks(document_id: str) -> list[KnowledgeChunkPreview]:
    document = knowledge_base.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return [
        KnowledgeChunkPreview(
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            document_name=chunk.document_name,
            content=chunk.content,
            page=chunk.page,
            source_type=chunk.source_type,
            permission_scope=chunk.permission_scope,
        )
        for chunk in knowledge_base.get_document_chunks(document_id)
    ]


@router.patch("/knowledge/documents/{document_id}", response_model=KnowledgeDocument)
def update_document(document_id: str, payload: DocumentUpdateRequest) -> KnowledgeDocument:
    document = knowledge_base.update_document(
        document_id=document_id,
        permission_scope=payload.permission_scope,
        tags=payload.tags,
        summary=payload.summary,
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.delete("/knowledge/documents/{document_id}")
def delete_document(document_id: str) -> dict:
    deleted = knowledge_base.delete_document(document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"status": "deleted", "document_id": document_id}


@router.post("/knowledge/documents/{document_id}/reindex", response_model=KnowledgeDocument)
def reindex_document(document_id: str) -> KnowledgeDocument:
    document = knowledge_base.reindex_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found or file missing")
    return document


@router.post("/knowledge/bootstrap-samples", response_model=list[KnowledgeDocument])
def bootstrap_samples() -> list[KnowledgeDocument]:
    return knowledge_base.bootstrap_samples()


@router.post("/knowledge/rebuild-embeddings")
def rebuild_embeddings() -> dict[str, int]:
    return knowledge_base.rebuild_embeddings()


@router.post("/knowledge/rechunk")
def rechunk_documents() -> dict[str, int]:
    return knowledge_base.rechunk_all_documents()


@router.post("/knowledge/search")
def search_knowledge(payload: SearchRequest):
    return retriever.retrieve(
        query=payload.query,
        chunks=knowledge_base.all_chunks(),
        permission_scope=payload.permission_scope,
        top_k=payload.top_k,
        document_ids=payload.document_ids,
    )


@router.post("/chat/sessions", response_model=SessionRecord)
def create_session(payload: SessionCreateRequest) -> SessionRecord:
    return session_store.create_session(
        payload.user_id,
        permission_scope=payload.permission_scope,
        title=payload.title,
    )


@router.get("/chat/sessions", response_model=list[SessionSummary])
def list_sessions(user_id: str | None = None) -> list[SessionSummary]:
    return session_store.list_sessions(user_id)


@router.get("/chat/sessions/{session_id}", response_model=SessionRecord)
def get_session(session_id: str) -> SessionRecord:
    session = session_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.delete("/chat/sessions/{session_id}")
def delete_session(session_id: str) -> dict:
    deleted = session_store.delete(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"status": "deleted", "session_id": session_id}


@router.post("/chat/query", response_model=ChatResponse)
def chat(payload: ChatRequest, settings: Settings = Depends(get_settings)) -> ChatResponse:
    session = session_store.get_or_create(payload.session_id, payload.user_id)
    permission_scope = payload.permission_scope or session.permission_scope or settings.default_permission_scope
    cache_key = f"{session.session_id}:{permission_scope}:{payload.question.strip()}"
    session_store.append(session.session_id, "user", payload.question)
    cached = cache_service.get(cache_key)
    if cached is not None:
        session_store.append(session.session_id, "assistant", cached["answer"], metadata=cached)
        cached.pop("cache_hit", None)
        return ChatResponse(**cached, cache_hit=True)

    session_store.begin_assistant_run(session.session_id, payload.question)

    def publish_progress(snapshot: dict) -> None:
        trace = snapshot.get("agent_trace", [])
        latest = trace[-1]["label"] if trace else "初始化"
        content = f"多 Agent 正在执行：已完成 {len(trace)} 个步骤，当前节点 {latest}。"
        session_store.update_pending_assistant(
            session.session_id,
            content=content,
            metadata_updates=snapshot,
        )

    try:
        state = workflow.run(
            question=payload.question,
            permission_scope=permission_scope,
            history=[message.model_dump() for message in session.messages[-settings.max_history_messages :]],
            progress_callback=publish_progress,
        )
    except Exception as exc:
        session_store.finalize_pending_assistant(
            session.session_id,
            "本轮问答执行失败，请稍后重试。",
            metadata={
                "status": "failed",
                "question": payload.question,
                "answer": "本轮问答执行失败，请稍后重试。",
                "confidence": 0,
                "citations": [],
                "route": "failed",
                "used_history": min(len(session.messages), settings.max_history_messages),
                "warning": str(exc),
                "follow_up_questions": [],
                "agent_trace": [],
            },
        )
        raise
    answer = state.get("answer", "未能生成答案。")

    response = ChatResponse(
        session_id=session.session_id,
        answer=answer,
        confidence=state.get("confidence", 0.1),
        citations=workflow.citations(state),
        route=state.get("route", "general"),
        used_history=min(len(session.messages), settings.max_history_messages),
        warning=state.get("warning", ""),
        follow_up_questions=state.get("follow_up_questions", []),
        agent_trace=state.get("agent_trace", []),
    )
    session_store.finalize_pending_assistant(
        session.session_id,
        answer,
        metadata=response.model_dump(mode="json"),
    )
    cache_service.set(cache_key, response.model_dump(mode="json"))
    return response


@router.post("/chat/feedback", response_model=ChatFeedbackResponse)
def submit_feedback(payload: ChatFeedbackRequest) -> ChatFeedbackResponse:
    feedback_store.record(
        session_id=payload.session_id,
        question=payload.question,
        answer=payload.answer,
        route=payload.route,
        score=payload.score,
        comment=payload.comment,
    )
    summary = feedback_store.route_preferences().get(payload.route, {})
    return ChatFeedbackResponse(
        route_avg_score=summary.get("avg_score", float(payload.score)),
        feedback_count=summary.get("feedback_count", 1),
    )
