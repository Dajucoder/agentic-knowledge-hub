from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.schemas.knowledge import KnowledgeChunk
from app.services.milvus_store import MilvusStore
from app.utils.text import cosine_similarity, deterministic_embedding, keyword_score, normalize_vector


class EmbeddingService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.remote_enabled = True
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        if not self.settings.openai_api_key or not self.remote_enabled:
            return None
        try:
            from openai import OpenAI

            self._client = OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_base_url,
                timeout=self.settings.llm_timeout_seconds,
                max_retries=0,
            )
        except Exception:
            self.remote_enabled = False
            self._client = None
        return self._client

    def _normalize(self, vector: list[float]) -> list[float]:
        if not self.settings.embedding_normalize:
            return vector
        return normalize_vector(vector)

    def _fallback_embeddings(self, texts: list[str]) -> list[list[float]]:
        dims = self.settings.embedding_dimensions if self.settings.embedding_dimensions > 0 else 64
        return [
            deterministic_embedding(
                text,
                dims=dims,
                normalize=self.settings.embedding_normalize,
            )
            for text in texts
        ]

    def _remote_embed_batch(self, texts: list[str]) -> list[list[float]] | None:
        client = self._get_client()
        if client is None:
            return None
        payload: dict[str, Any] = {
            "model": self.settings.embedding_model,
            "input": texts if len(texts) > 1 else texts[0],
        }
        if self.settings.embedding_dimensions > 0:
            payload["dimensions"] = self.settings.embedding_dimensions
        if self.settings.embedding_encoding_format:
            payload["encoding_format"] = self.settings.embedding_encoding_format
        try:
            result = client.embeddings.create(**payload)
        except Exception:
            slim_payload = {
                "model": self.settings.embedding_model,
                "input": texts if len(texts) > 1 else texts[0],
            }
            try:
                result = client.embeddings.create(**slim_payload)
            except Exception:
                self.remote_enabled = False
                self._client = None
                return None
        return [self._normalize(list(item.embedding)) for item in result.data]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        batch_size = max(1, self.settings.embedding_batch_size)
        batches = [texts[index : index + batch_size] for index in range(0, len(texts), batch_size)]
        embeddings: list[list[float]] = []
        for batch in batches:
            remote_vectors = self._remote_embed_batch(batch)
            if remote_vectors is not None:
                embeddings.extend(remote_vectors)
            else:
                embeddings.extend(self._fallback_embeddings(batch))
        return embeddings

    def embed(self, text: str) -> list[float]:
        vectors = self.embed_many([text])
        return vectors[0] if vectors else []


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
        candidate_limit = max(top_k, top_k * self.settings.retrieval_candidate_multiplier)
        vector_score_map = (
            self.milvus.search(query_vec, permission_scope, candidate_limit, document_ids)
            if self.milvus and self.milvus.available
            else {}
        )
        vector_weight = self.settings.retrieval_vector_weight
        keyword_weight = self.settings.retrieval_keyword_weight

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
            total_score = vector_weight * vector_score + keyword_weight * bm25_score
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
