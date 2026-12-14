"""Embedders used by the tool selector (module 02).

* ``HashingEmbedder``: offline, zero cost, no download. Character n-gram hashing into a
  fixed-size vector. Good enough to teach the mechanics; it is NOT as accurate as a real model.
* ``OpenAICompatibleEmbedder``: calls ``/v1/embeddings`` on OpenAI (default) or any compatible
  server such as Ollama or vLLM. Configure with EMBED_PROVIDER, EMBED_MODEL, EMBED_BASE_URL.
"""

from __future__ import annotations

import hashlib
import math
import os
import re


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


class HashingEmbedder:
    name = "hashing-ngrams (offline)"

    def __init__(self, dim: int = 512, ngram: tuple[int, ...] = (3, 4)):
        self.dim = dim
        self.ngram = ngram

    def embed(self, text: str) -> list[float]:
        text = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
        text = " ".join(text.split())
        vec = [0.0] * self.dim
        padded = f" {text} "
        for n in self.ngram:
            for i in range(len(padded) - n + 1):
                h = int(hashlib.md5(padded[i : i + n].encode(), usedforsecurity=False).hexdigest(), 16)
                vec[h % self.dim] += 1.0
        return vec


class OpenAICompatibleEmbedder:
    def __init__(self, model: str | None = None, base_url: str | None = None, api_key: str | None = None):
        from openai import OpenAI

        provider = os.getenv("EMBED_PROVIDER", "openai").lower()
        default_url = {"ollama": "http://localhost:11434/v1"}.get(provider)
        self.model = model or os.getenv("EMBED_MODEL", "nomic-embed-text" if provider == "ollama" else "text-embedding-3-small")
        self.client = OpenAI(
            base_url=base_url or os.getenv("EMBED_BASE_URL") or default_url,
            api_key=api_key or os.getenv("EMBED_API_KEY") or os.getenv("OPENAI_API_KEY") or "not-needed",
        )
        self.name = f"{provider}:{self.model}"

    def embed(self, text: str) -> list[float]:
        return self.client.embeddings.create(model=self.model, input=text).data[0].embedding


def get_embedder():
    """HashingEmbedder unless EMBED_PROVIDER is set to openai/ollama/vllm/openai_compatible."""
    if os.getenv("EMBED_PROVIDER"):
        return OpenAICompatibleEmbedder()
    return HashingEmbedder()
