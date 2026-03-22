from __future__ import annotations

from datetime import datetime

from app.core.config import get_settings
from app.repositories.storage import JsonStore


class FeedbackStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.store = JsonStore(self.settings.feedback_path)
        self._items: list[dict] = self.store.load()

    def _flush(self) -> None:
        self.store.save(self._items)

    def record(
        self,
        *,
        session_id: str,
        question: str,
        answer: str,
        route: str,
        score: int,
        comment: str = "",
    ) -> dict:
        item = {
            "session_id": session_id,
            "question": question,
            "answer": answer,
            "route": route,
            "score": int(score),
            "comment": comment,
            "created_at": datetime.utcnow().isoformat(),
        }
        self._items.append(item)
        self._flush()
        return item

    def route_preferences(self) -> dict[str, dict]:
        grouped: dict[str, list[int]] = {}
        for item in self._items:
            grouped.setdefault(item.get("route", "general"), []).append(int(item.get("score", 0)))
        preferences: dict[str, dict] = {}
        for route, scores in grouped.items():
            if not scores:
                continue
            avg_score = sum(scores) / len(scores)
            positive_rate = len([score for score in scores if score >= 4]) / len(scores)
            preferences[route] = {
                "avg_score": round(avg_score, 2),
                "feedback_count": len(scores),
                "positive_rate": round(positive_rate, 2),
            }
        return preferences

    def summary(self) -> dict:
        preferences = self.route_preferences()
        updated_at = self._items[-1]["created_at"] if self._items else None
        route_stats = [
            {
                "route": route,
                "avg_score": stats["avg_score"],
                "feedback_count": stats["feedback_count"],
                "positive_rate": stats["positive_rate"],
            }
            for route, stats in sorted(
                preferences.items(),
                key=lambda item: (item[1]["avg_score"], item[1]["feedback_count"]),
                reverse=True,
            )
        ]
        return {
            "feedback_count": len(self._items),
            "updated_at": updated_at,
            "route_stats": route_stats,
        }
