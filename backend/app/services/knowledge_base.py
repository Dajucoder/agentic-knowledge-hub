from __future__ import annotations

from collections import Counter
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.repositories.mysql_repository import MySQLRepository
from app.repositories.storage import JsonStore
from app.schemas.knowledge import KnowledgeChunk, KnowledgeDocument, KnowledgeStats
from app.services.document_parser import DocumentParser
from app.services.milvus_store import MilvusStore
from app.services.retrieval import EmbeddingService
from app.utils.text import chunk_text


class KnowledgeBaseService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.parser = DocumentParser()
        self.embedding_service = EmbeddingService()
        self.store = JsonStore(self.settings.index_path)
        self.document_store = JsonStore(self.settings.documents_path)
        self.mysql = MySQLRepository() if self.settings.use_mysql else None
        self.milvus = MilvusStore() if self.settings.use_milvus else None
        self.documents: dict[str, KnowledgeDocument] = {}
        self.chunks: list[KnowledgeChunk] = []
        self._load()

    def _load(self) -> None:
        document_rows = self.mysql.load_documents() if self.mysql and self.mysql.available else []
        if not document_rows:
            document_rows = self.document_store.load()
        self.documents = {item["document_id"]: KnowledgeDocument(**item) for item in document_rows}
        for document in self.documents.values():
            document.chunk_count = 0
        items = self.mysql.load_chunks() if self.mysql and self.mysql.available else []
        if not items:
            items = self.store.load()
        self.chunks = [KnowledgeChunk(**item) for item in items]
        for chunk in self.chunks:
            if chunk.document_id not in self.documents:
                self.documents[chunk.document_id] = KnowledgeDocument(
                    document_id=chunk.document_id,
                    filename=chunk.document_name,
                    content_type=chunk.source_type,
                    permission_scope=chunk.permission_scope,
                    chunk_count=0,
                )
            self.documents[chunk.document_id].chunk_count += 1
        self._flush()

    def _flush(self) -> None:
        chunk_payload = [chunk.model_dump() for chunk in self.chunks]
        document_payload = [document.model_dump(mode="json") for document in self.documents.values()]
        self.store.save(chunk_payload)
        self.document_store.save(document_payload)
        if self.mysql and self.mysql.available:
            for item in document_payload:
                self.mysql.upsert_document(item)
            self.mysql.upsert_chunks(chunk_payload)
        if self.milvus and self.milvus.available:
            self.milvus.upsert_chunks(chunk_payload)

    def ingest_file(self, path: str, filename: str, permission_scope: str) -> tuple[str, int]:
        document_id = str(uuid4())
        blocks = self.parser.parse(path)
        created_chunks: list[KnowledgeChunk] = []

        for block in blocks:
            pieces = chunk_text(
                text=block["content"],
                chunk_size=self.settings.chunk_size,
                chunk_overlap=self.settings.chunk_overlap,
            )
            for idx, piece in enumerate(pieces):
                created_chunks.append(
                    KnowledgeChunk(
                        chunk_id=f"{document_id}-{idx}",
                        document_id=document_id,
                        document_name=filename,
                        content=piece,
                        page=block.get("page"),
                        source_type=block.get("type", "text"),
                        permission_scope=permission_scope,
                        metadata={"embedding": self.embedding_service.embed(piece)},
                    )
                )

        if not created_chunks:
            placeholder = f"文档 {filename} 已上传，但暂未解析出正文内容，可结合 OCR 或视觉模型增强。"
            created_chunks.append(
                KnowledgeChunk(
                    chunk_id=f"{document_id}-0",
                    document_id=document_id,
                    document_name=filename,
                    content=placeholder,
                    source_type="placeholder",
                    permission_scope=permission_scope,
                    metadata={"embedding": self.embedding_service.embed(placeholder)},
                )
            )

        now = datetime.utcnow()
        self.documents[document_id] = KnowledgeDocument(
            document_id=document_id,
            filename=filename,
            content_type=Path(filename).suffix.lower().lstrip(".") or "text",
            permission_scope=permission_scope,
            chunk_count=len(created_chunks),
            summary=created_chunks[0].content[:140],
            file_path=path,
            created_at=now,
            updated_at=now,
        )
        self.chunks.extend(created_chunks)
        self._flush()
        return document_id, len(created_chunks)

    def list_documents(self) -> list[KnowledgeDocument]:
        return sorted(self.documents.values(), key=lambda item: item.updated_at, reverse=True)

    def get_document(self, document_id: str) -> KnowledgeDocument | None:
        return self.documents.get(document_id)

    def get_document_chunks(self, document_id: str) -> list[KnowledgeChunk]:
        return [chunk for chunk in self.chunks if chunk.document_id == document_id]

    def delete_document(self, document_id: str, remove_file: bool = True) -> bool:
        document = self.documents.pop(document_id, None)
        if document is None:
            return False
        self.chunks = [chunk for chunk in self.chunks if chunk.document_id != document_id]
        if self.mysql and self.mysql.available:
            self.mysql.delete_document(document_id)
        if self.milvus and self.milvus.available:
            self.milvus.delete_by_document(document_id)
        if remove_file and document.file_path:
            try:
                path = Path(document.file_path)
                if path.exists():
                    path.unlink()
            except Exception:
                pass
        self._flush()
        return True

    def update_document(
        self,
        document_id: str,
        permission_scope: str | None = None,
        tags: list[str] | None = None,
        summary: str | None = None,
    ) -> KnowledgeDocument | None:
        document = self.documents.get(document_id)
        if document is None:
            return None
        if permission_scope is not None:
            document.permission_scope = permission_scope
            for chunk in self.chunks:
                if chunk.document_id == document_id:
                    chunk.permission_scope = permission_scope
        if tags is not None:
            document.tags = tags
        if summary is not None:
            document.summary = summary
        document.updated_at = datetime.utcnow()
        self._flush()
        return document

    def reindex_document(self, document_id: str) -> KnowledgeDocument | None:
        document = self.documents.get(document_id)
        if document is None or not document.file_path:
            return None
        file_path = document.file_path
        filename = document.filename
        permission_scope = document.permission_scope
        tags = document.tags
        self.delete_document(document_id, remove_file=False)
        new_document_id, _ = self.ingest_file(file_path, filename, permission_scope)
        recreated = self.documents[new_document_id]
        recreated.tags = tags
        recreated.source = "reindexed"
        self._flush()
        return recreated

    def stats(self) -> KnowledgeStats:
        scopes = Counter(document.permission_scope for document in self.documents.values())
        source_types = Counter(document.content_type for document in self.documents.values())
        return KnowledgeStats(
            total_documents=len(self.documents),
            total_chunks=len(self.chunks),
            scopes=dict(scopes),
            source_types=dict(source_types),
            indexed_files=[document.filename for document in self.list_documents()[:8]],
        )

    def rebuild_embeddings(self) -> dict[str, int]:
        refreshed = 0
        for chunk in self.chunks:
            chunk.metadata["embedding"] = self.embedding_service.embed(chunk.content)
            refreshed += 1
        self._flush()
        return {
            "documents": len(self.documents),
            "chunks": len(self.chunks),
            "refreshed_embeddings": refreshed,
        }

    def bootstrap_samples(self) -> list[KnowledgeDocument]:
        sample_dir = Path(self.settings.sample_dir)
        sample_dir.mkdir(parents=True, exist_ok=True)
        created: list[KnowledgeDocument] = []
        for sample_path in sorted(sample_dir.glob("*")):
            if not sample_path.is_file():
                continue
            if any(document.filename == sample_path.name for document in self.documents.values()):
                continue
            document_id, _ = self.ingest_file(
                path=str(sample_path),
                filename=sample_path.name,
                permission_scope="public",
            )
            created.append(self.documents[document_id])
        return created

    def all_chunks(self) -> list[KnowledgeChunk]:
        return list(self.chunks)
