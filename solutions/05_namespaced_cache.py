"""Solution, module 05: a cache must not leak answers across users.

A semantic cache keyed only by meaning can return user A's answer to user B (for example "what is my
balance"). Scope every entry and lookup to a namespace, such as a tenant or user id.
"""

from token_lab import SemanticCache


class NamespacedCache:
    def __init__(self, embedder, threshold=0.8, **kw):
        self._make = lambda: SemanticCache(embedder, threshold=threshold, **kw)
        self._caches: dict[str, SemanticCache] = {}

    def _for(self, ns: str) -> SemanticCache:
        return self._caches.setdefault(ns, self._make())

    def lookup(self, ns: str, question: str):
        return self._for(ns).lookup(question)

    def store(self, ns: str, question: str, answer: str):
        self._for(ns).store(question, answer)
