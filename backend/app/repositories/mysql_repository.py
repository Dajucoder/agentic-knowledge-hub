from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime
from typing import Iterator
from urllib.parse import urlparse

import pymysql

from app.core.config import get_settings


class MySQLRepository:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._conn_kwargs = self._parse_dsn(self.settings.mysql_dsn)
        self.available = False
        self._bootstrap()

    def _parse_dsn(self, dsn: str) -> dict:
        parsed = urlparse(dsn)
        return {
            "host": parsed.hostname or "localhost",
            "port": parsed.port or 3306,
            "user": parsed.username or "root",
            "password": parsed.password or "",
            "database": (parsed.path or "/knowledge_hub").lstrip("/"),
            "charset": "utf8mb4",
            "autocommit": True,
            "cursorclass": pymysql.cursors.DictCursor,
        }

    @contextmanager
    def connect(self) -> Iterator[pymysql.connections.Connection]:
        connection = pymysql.connect(**self._conn_kwargs)
        try:
            yield connection
        finally:
            connection.close()

    def _bootstrap(self) -> None:
        try:
            with self.connect() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        CREATE TABLE IF NOT EXISTS knowledge_documents (
                            document_id VARCHAR(64) PRIMARY KEY,
                            filename VARCHAR(255) NOT NULL,
                            content_type VARCHAR(64) NOT NULL,
                            permission_scope VARCHAR(64) NOT NULL,
                            chunk_count INT NOT NULL,
                            status VARCHAR(32) NOT NULL,
                            summary TEXT,
                            file_path TEXT,
                            tags_json LONGTEXT,
                            source VARCHAR(64),
                            created_at DATETIME NOT NULL,
                            updated_at DATETIME NOT NULL
                        )
                        """
                    )
                    cursor.execute(
                        """
                        CREATE TABLE IF NOT EXISTS knowledge_chunks (
                            chunk_id VARCHAR(128) PRIMARY KEY,
                            document_id VARCHAR(64) NOT NULL,
                            document_name VARCHAR(255) NOT NULL,
                            content LONGTEXT NOT NULL,
                            page INT NULL,
                            source_type VARCHAR(64) NOT NULL,
                            permission_scope VARCHAR(64) NOT NULL,
                            metadata_json LONGTEXT,
                            updated_at DATETIME NOT NULL,
                            INDEX idx_document_id (document_id),
                            INDEX idx_permission_scope (permission_scope)
                        )
                        """
                    )
                    cursor.execute(
                        """
                        CREATE TABLE IF NOT EXISTS chat_sessions (
                            session_id VARCHAR(64) PRIMARY KEY,
                            user_id VARCHAR(128) NOT NULL,
                            title VARCHAR(255) NOT NULL,
                            permission_scope VARCHAR(64) NOT NULL,
                            created_at DATETIME NOT NULL,
                            updated_at DATETIME NOT NULL,
                            messages_json LONGTEXT NOT NULL,
                            INDEX idx_user_id (user_id),
                            INDEX idx_updated_at (updated_at)
                        )
                        """
                    )
            self.available = True
        except Exception:
            self.available = False

    def load_documents(self) -> list[dict]:
        if not self.available:
            return []
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT * FROM knowledge_documents ORDER BY updated_at DESC")
                rows = cursor.fetchall()
        for row in rows:
            row["tags"] = json.loads(row.pop("tags_json") or "[]")
        return rows

    def load_chunks(self) -> list[dict]:
        if not self.available:
            return []
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT * FROM knowledge_chunks ORDER BY updated_at DESC")
                rows = cursor.fetchall()
        for row in rows:
            row["metadata"] = json.loads(row.pop("metadata_json") or "{}")
        return rows

    def load_sessions(self) -> list[dict]:
        if not self.available:
            return []
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT * FROM chat_sessions ORDER BY updated_at DESC")
                rows = cursor.fetchall()
        for row in rows:
            row["messages"] = json.loads(row.pop("messages_json") or "[]")
        return rows

    def upsert_document(self, item: dict) -> None:
        if not self.available:
            return
        payload = dict(item)
        payload["tags_json"] = json.dumps(payload.pop("tags", []), ensure_ascii=False)
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO knowledge_documents (
                        document_id, filename, content_type, permission_scope, chunk_count, status,
                        summary, file_path, tags_json, source, created_at, updated_at
                    ) VALUES (
                        %(document_id)s, %(filename)s, %(content_type)s, %(permission_scope)s, %(chunk_count)s, %(status)s,
                        %(summary)s, %(file_path)s, %(tags_json)s, %(source)s, %(created_at)s, %(updated_at)s
                    )
                    ON DUPLICATE KEY UPDATE
                        filename=VALUES(filename),
                        content_type=VALUES(content_type),
                        permission_scope=VALUES(permission_scope),
                        chunk_count=VALUES(chunk_count),
                        status=VALUES(status),
                        summary=VALUES(summary),
                        file_path=VALUES(file_path),
                        tags_json=VALUES(tags_json),
                        source=VALUES(source),
                        updated_at=VALUES(updated_at)
                    """,
                    payload,
                )

    def upsert_chunks(self, items: list[dict]) -> None:
        if not self.available or not items:
            return
        now = datetime.utcnow()
        payloads = []
        for item in items:
            payload = dict(item)
            payload["metadata_json"] = json.dumps(payload.pop("metadata", {}), ensure_ascii=False)
            payload["updated_at"] = now
            payloads.append(payload)
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO knowledge_chunks (
                        chunk_id, document_id, document_name, content, page, source_type,
                        permission_scope, metadata_json, updated_at
                    ) VALUES (
                        %(chunk_id)s, %(document_id)s, %(document_name)s, %(content)s, %(page)s, %(source_type)s,
                        %(permission_scope)s, %(metadata_json)s, %(updated_at)s
                    )
                    ON DUPLICATE KEY UPDATE
                        document_id=VALUES(document_id),
                        document_name=VALUES(document_name),
                        content=VALUES(content),
                        page=VALUES(page),
                        source_type=VALUES(source_type),
                        permission_scope=VALUES(permission_scope),
                        metadata_json=VALUES(metadata_json),
                        updated_at=VALUES(updated_at)
                    """,
                    payloads,
                )

    def upsert_session(self, item: dict) -> None:
        if not self.available:
            return
        payload = dict(item)
        payload["messages_json"] = json.dumps(payload.pop("messages", []), ensure_ascii=False)
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO chat_sessions (
                        session_id, user_id, title, permission_scope, created_at, updated_at, messages_json
                    ) VALUES (
                        %(session_id)s, %(user_id)s, %(title)s, %(permission_scope)s, %(created_at)s, %(updated_at)s, %(messages_json)s
                    )
                    ON DUPLICATE KEY UPDATE
                        user_id=VALUES(user_id),
                        title=VALUES(title),
                        permission_scope=VALUES(permission_scope),
                        updated_at=VALUES(updated_at),
                        messages_json=VALUES(messages_json)
                    """,
                    payload,
                )

    def delete_document(self, document_id: str) -> None:
        if not self.available:
            return
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM knowledge_chunks WHERE document_id=%s", (document_id,))
                cursor.execute("DELETE FROM knowledge_documents WHERE document_id=%s", (document_id,))

    def delete_session(self, session_id: str) -> None:
        if not self.available:
            return
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM chat_sessions WHERE session_id=%s", (session_id,))
