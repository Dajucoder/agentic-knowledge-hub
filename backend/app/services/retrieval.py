from __future__ import annotations

from app.core.config import get_settings
from app.schemas.knowledge import KnowledgeChunk
from app.services.milvus_store import MilvusStore
from app.utils.text import cosine_similarity, deterministic_embedding, keyword_score


class EmbeddingService:
    def __init__(self) -> None:
        self.remote_enabled = True

    def embed(self, text: str) -> list[float]:
        settings = get_settings()
        if settings.openai_api_key and self.remote_enabled:
            try:
                from openai import OpenAI

                client = OpenAI(
                    api_key=settings.openai_api_key,
                    base_url=settings.openai_base_url,
                    timeout=settings.llm_timeout_seconds,
                    max_retries=0,
                )
                result = client.embeddings.create(model=settings.embedding_model, input=text)
                return list(result.data[0].embedding)
            except Exception:
                self.remote_enabled = False
        return deterministic_embedding(text)


class HybridRetriever:
    def __init__(self, embedding_service: EmbeddingService) -> None:
        self.embedding_service = embedding_service
        self.settings = get_settings()
        self.milvus = MilvusStore() if self.settings.use_milvus else None

    def retrieve(
        self,
        query: str,
        chunks: list[KnowledgeChunk],
        permission_scope: str | None,
        top_k: int,
        document_ids: list[str] | None = None,
    ) -> list[dict]:
        query_vec = self.embedding_service.embed(query)
        candidates: list[dict] = []
        document_ids = document_ids or []
        vector_score_map = (
            self.milvus.search(query_vec, permission_scope, top_k * 4, document_ids)
            if self.milvus and self.milvus.available
            else {}
        )

        for chunk in chunks:
            if permission_scope and chunk.permission_scope not in {permission_scope, "public"}:
                continue
            if document_ids and chunk.document_id not in document_ids:
                continue
            if vector_score_map:
                vector_score = vector_score_map.get(chunk.chunk_id, 0.0)
            else:
                chunk_vec = chunk.metadata.get("embedding") or self.embedding_service.embed(chunk.content)
                vector_score = cosine_similarity(query_vec, chunk_vec)
            bm25_score = keyword_score(query, chunk.content)
            total_score = 0.7 * vector_score + 0.3 * bm25_score
            candidates.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "document_name": chunk.document_name,
                    "content": chunk.content,
                    "page": chunk.page,
                    "score": total_score,
                    "source_type": chunk.source_type,
                    "permission_scope": chunk.permission_scope,
                }
            )

        ranked = sorted(candidates, key=lambda item: item["score"], reverse=True)
        return ranked[:top_k]
