from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DocumentIngestResponse(BaseModel):
    document_id: str
    filename: str
    chunks: int
    status: str = "indexed"


class KnowledgeDocument(BaseModel):
    document_id: str
    filename: str
    content_type: str
    permission_scope: str
    chunk_count: int
    status: str = "indexed"
    summary: str = ""
    file_path: str = ""
    tags: list[str] = Field(default_factory=list)
    source: str = "upload"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class KnowledgeChunk(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    content: str = Field(..., min_length=1)
    page: int | None = None
    source_type: str = "text"
    permission_scope: str = "public"
    metadata: dict = Field(default_factory=dict)


class KnowledgeChunkPreview(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    content: str
    page: int | None = None
    source_type: str = "text"
    permission_scope: str = "public"


class SearchRequest(BaseModel):
    query: str
    permission_scope: str | None = None
    top_k: int = 5
    document_ids: list[str] = Field(default_factory=list)


class DocumentUpdateRequest(BaseModel):
    permission_scope: str | None = None
    tags: list[str] | None = None
    summary: str | None = None


class KnowledgeStats(BaseModel):
    total_documents: int
    total_chunks: int
    scopes: dict[str, int]
    source_types: dict[str, int]
    indexed_files: list[str]
