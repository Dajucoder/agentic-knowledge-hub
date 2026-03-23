from __future__ import annotations

from hashlib import md5
from typing import Any

from app.core.config import get_settings


class MilvusStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.enabled = self.settings.use_milvus
        self.client = None
        self._dimension: int | None = None
        self.available = False
        if self.enabled:
            self._connect()

    def _connect(self) -> None:
        try:
            from pymilvus import MilvusClient

            self.client = MilvusClient(uri=self.settings.milvus_uri)
            self.available = True
        except Exception:
            self.available = False

    def _ensure_collection(self, dimension: int) -> None:
        if not self.available or self.client is None:
            return
        if self._dimension == dimension:
            return
        self._dimension = dimension
        try:
            if self.client.has_collection(self.settings.milvus_collection):
                return
            self._create_collection(dimension)
        except Exception:
            self.available = False

    def _create_collection(self, dimension: int) -> None:
        if self.client is None:
            return
        self.client.create_collection(
            collection_name=self.settings.milvus_collection,
            dimension=dimension,
            metric_type=self.settings.milvus_metric_type,
            consistency_level="Strong",
        )

    def reset_collection(self, dimension: int) -> None:
        if not self.available or self.client is None:
            return
        try:
            if self.client.has_collection(self.settings.milvus_collection):
                self.client.drop_collection(self.settings.milvus_collection)
            self._dimension = dimension
            self._create_collection(dimension)
        except Exception:
            self.available = False

    @staticmethod
    def _is_dimension_mismatch(error: Exception) -> bool:
        message = str(error).lower()
        return (
            "vector dimension mismatch" in message
            or ("schema dim" in message and "actual" in message)
            or ("invalid parameter" in message and "expected" in message and "actual" in message)
        )

    def upsert_chunks(self, chunks: list[dict]) -> None:
        if not self.available or not chunks or self.client is None:
            return
        vectors = [chunk.get("metadata", {}).get("embedding") for chunk in chunks]
        vectors = [vector for vector in vectors if vector]
        if not vectors:
            return
        self._ensure_collection(len(vectors[0]))
        if not self.available or self.client is None:
            return
        payload = []
        for chunk in chunks:
            embedding = chunk.get("metadata", {}).get("embedding")
            if not embedding:
                continue
            payload.append(
                {
                    "id": self._to_int64_id(chunk["chunk_id"]),
                    "chunk_key": chunk["chunk_id"],
                    "vector": embedding,
                    "document_id": chunk["document_id"],
                    "document_name": chunk["document_name"],
                    "permission_scope": chunk["permission_scope"],
                    "source_type": chunk["source_type"],
                    "page": chunk.get("page"),
                    "content": chunk["content"][:2000],
                }
            )
        if not payload:
            return
        try:
            self.client.upsert(collection_name=self.settings.milvus_collection, data=payload)
            self.client.flush(collection_name=self.settings.milvus_collection)
        except Exception as exc:
            if self._is_dimension_mismatch(exc):
                try:
                    self.reset_collection(len(payload[0]["vector"]))
                    self.client.upsert(collection_name=self.settings.milvus_collection, data=payload)
                    self.client.flush(collection_name=self.settings.milvus_collection)
                    return
                except Exception:
                    self.available = False
                    return
            self.available = False

    def delete_by_document(self, document_id: str) -> None:
        if not self.available or self.client is None:
            return
        try:
            self.client.delete(
                collection_name=self.settings.milvus_collection,
                filter=f'document_id == "{document_id}"',
            )
        except Exception:
            self.available = False

    def search(
        self,
        query_vector: list[float],
        permission_scope: str | None,
        top_k: int,
        document_ids: list[str] | None = None,
    ) -> dict[str, float]:
        if not self.available or self.client is None or not query_vector:
            return {}
        filters: list[str] = []
        if permission_scope:
            filters.append(
                f'(permission_scope == "{permission_scope}" or permission_scope == "public")'
            )
        if document_ids:
            quoted = ", ".join(f'"{item}"' for item in document_ids)
            filters.append(f"document_id in [{quoted}]")
        expression = " and ".join(filters) if filters else ""
        try:
            response = self.client.search(
                collection_name=self.settings.milvus_collection,
                data=[query_vector],
                limit=top_k,
                filter=expression or None,
                output_fields=["id"],
            )
        except Exception as exc:
            if self._is_dimension_mismatch(exc):
                self.reset_collection(len(query_vector))
                return {}
            self.available = False
            return {}
        score_map: dict[str, float] = {}
        for item in response[0]:
            entity: dict[str, Any] = item.get("entity", {})
            chunk_id = entity.get("chunk_key") or entity.get("id") or item.get("id")
            if chunk_id:
                score_map[str(chunk_id)] = float(item.get("distance", 0.0))
        return score_map

    @staticmethod
    def _to_int64_id(value: str) -> int:
        raw = md5(value.encode("utf-8")).digest()[:8]
        return int.from_bytes(raw, byteorder="big", signed=False) & ((1 << 63) - 1)
