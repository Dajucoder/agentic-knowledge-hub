from __future__ import annotations

import json
import time

from app.core.config import get_settings


class CacheService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._items: dict[str, tuple[float, dict]] = {}
        self.redis_client = None
        if self.settings.use_redis:
            self._init_redis()

    def _init_redis(self) -> None:
        try:
            import redis

            client = redis.Redis.from_url(self.settings.redis_url, decode_responses=True)
            client.ping()
            self.redis_client = client
        except Exception:
            self.redis_client = None

    def get(self, key: str) -> dict | None:
        if self.redis_client is not None:
            try:
                value = self.redis_client.get(f"qa-cache:{key}")
                return json.loads(value) if value else None
            except Exception:
                self.redis_client = None
        item = self._items.get(key)
        if item is None:
            return None
        expires_at, value = item
        if time.time() > expires_at:
            self._items.pop(key, None)
            return None
        return value

    def set(self, key: str, value: dict) -> None:
        if self.redis_client is not None:
            try:
                self.redis_client.setex(
                    f"qa-cache:{key}",
                    self.settings.cache_ttl_seconds,
                    json.dumps(value, ensure_ascii=False),
                )
                return
            except Exception:
                self.redis_client = None
        expires_at = time.time() + self.settings.cache_ttl_seconds
        self._items[key] = (expires_at, value)

    def clear(self) -> None:
        if self.redis_client is not None:
            try:
                keys = self.redis_client.keys("qa-cache:*")
                if keys:
                    self.redis_client.delete(*keys)
            except Exception:
                self.redis_client = None
        self._items.clear()
