"""A small in-memory semantic cache for agent answers.

Same idea as the Valkey / DynamoDB versions in elizabethfuentes12/agent-semantic-cache-sample-for-aws,
reduced to the mechanics so it runs anywhere: embed the question, look for a stored question whose
cosine similarity is above a threshold, and return the stored answer instead of calling the model.

Rules worth teaching:
* The threshold is a precision/recall trade-off. Too low returns wrong answers, too high never hits.
* Never cache answers that depend on live state (prices, weather). Use ``ttl_seconds`` or skip the cache.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from .embeddings import cosine


@dataclass
class CacheEntry:
    question: str
    answer: str
    vector: list[float]
    created: float


class SemanticCache:
    def __init__(self, embedder, threshold: float = 0.85, ttl_seconds: float | None = None, clock=time.time):
        self.embedder = embedder
        self.threshold = threshold
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._entries: list[CacheEntry] = []
        self.hits = 0
        self.misses = 0

    def lookup(self, question: str) -> tuple[str | None, float]:
        """Return (answer, similarity). answer is None on a miss."""
        now = self._clock()
        vec = self.embedder.embed(question)
        best, best_sim = None, 0.0
        for e in self._entries:
            if self.ttl_seconds is not None and now - e.created > self.ttl_seconds:
                continue
            sim = cosine(vec, e.vector)
            if sim > best_sim:
                best, best_sim = e, sim
        if best is not None and best_sim >= self.threshold:
            self.hits += 1
            return best.answer, best_sim
        self.misses += 1
        return None, best_sim

    def store(self, question: str, answer: str) -> None:
        self._entries.append(CacheEntry(question, answer, self.embedder.embed(question), self._clock()))

    def stats(self) -> dict:
        total = self.hits + self.misses
        return {"hits": self.hits, "misses": self.misses, "hit_rate": round(self.hits / total, 2) if total else 0.0}


def cached_call(cache: SemanticCache, question: str, call_model) -> tuple[str, bool]:
    """Return (answer, from_cache). ``call_model(question) -> str`` is only invoked on a miss."""
    answer, _ = cache.lookup(question)
    if answer is not None:
        return answer, True
    answer = call_model(question)
    cache.store(question, answer)
    return answer, False
