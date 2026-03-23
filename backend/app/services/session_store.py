from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import json
from uuid import uuid4

from app.core.config import get_settings
from app.repositories.mysql_repository import MySQLRepository
from app.repositories.storage import JsonStore
from app.schemas.chat import Message, SessionRecord, SessionSummary


class SessionStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.store = JsonStore(self.settings.sessions_path)
        self.mysql = MySQLRepository() if self.settings.use_mysql else None
        self._sessions: dict[str, SessionRecord] = {}
        self._user_sessions: dict[str, list[str]] = defaultdict(list)
        self.redis_client = None
        if self.settings.use_redis:
            self._init_redis()
        self._load()

    def _init_redis(self) -> None:
        try:
            import redis

            client = redis.Redis.from_url(self.settings.redis_url, decode_responses=True)
            client.ping()
            self.redis_client = client
        except Exception:
            self.redis_client = None

    def _load(self) -> None:
        rows = self.mysql.load_sessions() if self.mysql and self.mysql.available else []
        if not rows:
            rows = self.store.load()
        for item in rows:
            record = SessionRecord(**item)
            self._sessions[record.session_id] = record
            self._user_sessions[record.user_id].append(record.session_id)
            self._cache_session(record)

    def _flush(self) -> None:
        payload = [session.model_dump(mode="json") for session in self._sessions.values()]
        self.store.save(payload)
        if self.mysql and self.mysql.available:
            for item in payload:
                self.mysql.upsert_session(item)

    def _cache_session(self, session: SessionRecord) -> None:
        if self.redis_client is None:
            return
        try:
            self.redis_client.set(
                f"chat-session:{session.session_id}",
                json.dumps(session.model_dump(mode="json"), ensure_ascii=False),
            )
        except Exception:
            self.redis_client = None

    def create_session(
        self,
        user_id: str,
        permission_scope: str = "public",
        title: str | None = None,
    ) -> SessionRecord:
        session = SessionRecord(
            session_id=str(uuid4()),
            user_id=user_id,
            title=title or "新会话",
            permission_scope=permission_scope,
            messages=[],
        )
        self._sessions[session.session_id] = session
        self._user_sessions[user_id].append(session.session_id)
        self._flush()
        self._cache_session(session)
        return session

    def get_or_create(self, session_id: str | None, user_id: str) -> SessionRecord:
        if session_id and session_id in self._sessions:
            return self._sessions[session_id]
        return self.create_session(user_id)

    def append(self, session_id: str, role: str, content: str, metadata: dict | None = None) -> None:
        record = self._sessions[session_id]
        record.messages.append(Message(role=role, content=content, metadata=metadata or {}))
        record.updated_at = datetime.utcnow()
        if record.title == "新会话" and role == "user":
            record.title = content[:24]
        self._flush()
        self._cache_session(record)

    def begin_assistant_run(self, session_id: str, question: str) -> None:
        placeholder = {
            "status": "running",
            "question": question,
            "answer": "",
            "confidence": 0,
            "citations": [],
            "route": "processing",
            "used_history": 0,
            "warning": "",
            "follow_up_questions": [],
            "agent_trace": [],
        }
        self.append(
            session_id,
            "assistant",
            "正在分析问题并执行多 Agent 流程...",
            metadata=placeholder,
        )

    def update_pending_assistant(
        self,
        session_id: str,
        *,
        content: str | None = None,
        metadata_updates: dict | None = None,
    ) -> None:
        record = self._sessions[session_id]
        for message in reversed(record.messages):
            if message.role != "assistant" or message.metadata.get("status") != "running":
                continue
            if content is not None:
                message.content = content
            if metadata_updates:
                message.metadata.update(metadata_updates)
            record.updated_at = datetime.utcnow()
            self._flush()
            self._cache_session(record)
            return

    def finalize_pending_assistant(self, session_id: str, content: str, metadata: dict) -> None:
        record = self._sessions[session_id]
        for message in reversed(record.messages):
            if message.role != "assistant" or message.metadata.get("status") != "running":
                continue
            message.content = content
            message.metadata = metadata
            record.updated_at = datetime.utcnow()
            self._flush()
            self._cache_session(record)
            return
        self.append(session_id, "assistant", content, metadata=metadata)

    def get(self, session_id: str) -> SessionRecord | None:
        if self.redis_client is not None:
            try:
                payload = self.redis_client.get(f"chat-session:{session_id}")
                if payload:
                    record = SessionRecord(**json.loads(payload))
                    self._sessions[session_id] = record
                    return record
            except Exception:
                self.redis_client = None
        return self._sessions.get(session_id)

    def list_sessions(self, user_id: str | None = None) -> list[SessionSummary]:
        records = (
            [self._sessions[session_id] for session_id in self._user_sessions.get(user_id or "", [])]
            if user_id
            else list(self._sessions.values())
        )
        ordered = sorted(records, key=lambda item: item.updated_at, reverse=True)
        return [
            SessionSummary(
                session_id=item.session_id,
                user_id=item.user_id,
                title=item.title,
                permission_scope=item.permission_scope,
                message_count=len(item.messages),
                updated_at=item.updated_at,
            )
            for item in ordered
        ]

    def delete(self, session_id: str) -> bool:
        record = self._sessions.pop(session_id, None)
        if record is None:
            return False
        self._user_sessions[record.user_id] = [
            item for item in self._user_sessions[record.user_id] if item != session_id
        ]
        self._flush()
        if self.mysql and self.mysql.available:
            self.mysql.delete_session(session_id)
        if self.redis_client is not None:
            try:
                self.redis_client.delete(f"chat-session:{session_id}")
            except Exception:
                self.redis_client = None
        return True
