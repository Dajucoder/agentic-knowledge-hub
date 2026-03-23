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
        self._refresh_document_counts()
        if self._repair_legacy_chunking():
            self._refresh_document_counts()
        self._flush()

    def _refresh_document_counts(self) -> None:
        for document in self.documents.values():
            document.chunk_count = 0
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

    def _build_chunks(
        self,
        *,
        document_id: str,
        filename: str,
        permission_scope: str,
        blocks: list[dict],
    ) -> list[KnowledgeChunk]:
        created_chunks: list[KnowledgeChunk] = []
        for block in blocks:
            pieces = chunk_text(
                text=block["content"],
                chunk_size=self.settings.chunk_size,
                chunk_overlap=self.settings.chunk_overlap,
            )
            for piece in pieces:
                chunk_index = len(created_chunks)
                created_chunks.append(
                    KnowledgeChunk(
                        chunk_id=f"{document_id}-{chunk_index}",
                        document_id=document_id,
                        document_name=filename,
                        content=piece,
                        page=block.get("page"),
                        source_type=block.get("type", "text"),
                        permission_scope=permission_scope,
                        metadata={},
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
                    metadata={},
                )
            )
        embeddings = self.embedding_service.embed_many([chunk.content for chunk in created_chunks])
        for chunk, embedding in zip(created_chunks, embeddings):
            chunk.metadata["embedding"] = embedding
        return created_chunks

    def _resolve_document_path(self, file_path: str | None, filename: str) -> Path | None:
        candidates: list[Path] = []
        if file_path:
            original = Path(file_path)
            candidates.append(original)
            if "data" in original.parts:
                idx = original.parts.index("data")
                tail = Path(*original.parts[idx + 1 :])
                candidates.append(Path(self.settings.data_dir) / tail)
        if filename:
            basename = Path(filename).name
            candidates.extend(
                [
                    Path(self.settings.upload_dir) / basename,
                    Path(self.settings.sample_dir) / basename,
                    Path(self.settings.data_dir) / "uploads" / basename,
                    Path(self.settings.data_dir) / "samples" / basename,
                ]
            )

        seen: set[Path] = set()
        for candidate in candidates:
            if candidate in seen:
                continue
            seen.add(candidate)
            if candidate.exists() and candidate.is_file():
                return candidate
        return None

    def _write_document(
        self,
        *,
        document_id: str,
        filename: str,
        permission_scope: str,
        path: str,
        chunks: list[KnowledgeChunk],
        source: str = "upload",
        tags: list[str] | None = None,
        created_at: datetime | None = None,
    ) -> KnowledgeDocument:
        now = datetime.utcnow()
        document = KnowledgeDocument(
            document_id=document_id,
            filename=filename,
            content_type=Path(filename).suffix.lower().lstrip(".") or "text",
            permission_scope=permission_scope,
            chunk_count=len(chunks),
            summary=chunks[0].content[:140],
            file_path=path,
            created_at=created_at or now,
            updated_at=now,
            source=source,
            tags=tags or [],
        )
        self.documents[document_id] = document
        self.chunks = [chunk for chunk in self.chunks if chunk.document_id != document_id]
        self.chunks.extend(chunks)
        return document

    def _rebuild_document(
        self,
        *,
        document_id: str,
        file_path: str,
        filename: str,
        permission_scope: str,
        source: str,
        tags: list[str] | None = None,
        created_at: datetime | None = None,
    ) -> KnowledgeDocument:
        resolved_path = self._resolve_document_path(file_path, filename)
        if resolved_path is None:
            raise FileNotFoundError(f"source file not found: {file_path}")

        blocks = self.parser.parse(str(resolved_path))
        chunks = self._build_chunks(
            document_id=document_id,
            filename=filename,
            permission_scope=permission_scope,
            blocks=blocks,
        )
        document = self._write_document(
            document_id=document_id,
            filename=filename,
            permission_scope=permission_scope,
            path=str(resolved_path),
            chunks=chunks,
            source=source,
            tags=tags,
            created_at=created_at,
        )
        if self.mysql and self.mysql.available:
            self.mysql.delete_document(document_id)
        if self.milvus and self.milvus.available:
            self.milvus.delete_by_document(document_id)
        self._flush()
        return document

    def _repair_legacy_chunking(self) -> bool:
        changed = False
        for document in list(self.documents.values()):
            if document.chunk_count > 1 or not document.file_path:
                continue
            resolved_path = self._resolve_document_path(document.file_path, document.filename)
            if resolved_path is None:
                continue
            blocks = self.parser.parse(str(resolved_path))
            rebuilt_chunks = self._build_chunks(
                document_id=document.document_id,
                filename=document.filename,
                permission_scope=document.permission_scope,
                blocks=blocks,
            )
            if len(rebuilt_chunks) <= document.chunk_count:
                continue
            self.chunks = [chunk for chunk in self.chunks if chunk.document_id != document.document_id]
            self.chunks.extend(rebuilt_chunks)
            document.chunk_count = len(rebuilt_chunks)
            document.file_path = str(resolved_path)
            document.summary = rebuilt_chunks[0].content[:140]
            document.updated_at = datetime.utcnow()
            document.source = "reindexed"
            changed = True
        return changed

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
        created_chunks = self._build_chunks(
            document_id=document_id,
            filename=filename,
            permission_scope=permission_scope,
            blocks=blocks,
        )
        self._write_document(
            document_id=document_id,
            filename=filename,
            permission_scope=permission_scope,
            path=path,
            chunks=created_chunks,
        )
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
        try:
            return self._rebuild_document(
                document_id=document_id,
                file_path=document.file_path,
                filename=document.filename,
                permission_scope=document.permission_scope,
                source="reindexed",
                tags=document.tags,
                created_at=document.created_at,
            )
        except FileNotFoundError:
            return None

    def rechunk_all_documents(self) -> dict[str, int]:
        updated = 0
        skipped = 0
        for document in list(self.documents.values()):
            if not document.file_path:
                skipped += 1
                continue
            try:
                self._rebuild_document(
                    document_id=document.document_id,
                    file_path=document.file_path,
                    filename=document.filename,
                    permission_scope=document.permission_scope,
                    source="reindexed",
                    tags=document.tags,
                    created_at=document.created_at,
                )
                updated += 1
            except FileNotFoundError:
                skipped += 1
        return {
            "updated_documents": updated,
            "skipped_documents": skipped,
            "total_documents": len(self.documents),
            "chunk_size": int(self.settings.chunk_size),
            "chunk_overlap": int(self.settings.chunk_overlap),
        }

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
        embeddings = self.embedding_service.embed_many([chunk.content for chunk in self.chunks])
        for chunk, embedding in zip(self.chunks, embeddings):
            chunk.metadata["embedding"] = embedding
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
