"""Semantic tool selection: send the model only the tools relevant to the request.

Adapted from the idea in elizabethfuentes12/why-agents-fail-sample-for-amazon-agentcore
(02-semantic-tools-demo, ``SemanticToolHook``). That version uses Amazon Bedrock embeddings and Neo4j.
This version needs neither: tools are plain dicts and the embedder is pluggable
(``HashingEmbedder`` offline, or any OpenAI-compatible embedding model).

Every tool definition you send costs input tokens on EVERY request, whether or not it is used.
"""

from __future__ import annotations

from .embeddings import cosine
from .tokens import count_json_tokens


def tool_spec(name: str, description: str, params: dict | None = None) -> dict:
    """OpenAI-style function spec, which is what gets billed as input tokens."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": params or {"query": {"type": "string"}}},
        },
    }


class ToolSelector:
    def __init__(self, specs: list[dict], embedder):
        self.specs = specs
        self.embedder = embedder
        self._vecs = [embedder.embed(f"{s['function']['name'].replace('_', ' ')}: {s['function']['description']}") for s in specs]

    def select(self, query: str, top_k: int = 3) -> list[dict]:
        qv = self.embedder.embed(query)
        ranked = sorted(range(len(self.specs)), key=lambda i: cosine(qv, self._vecs[i]), reverse=True)
        return [self.specs[i] for i in ranked[:top_k]]

    def token_report(self, query: str, top_k: int = 3) -> dict:
        """Estimated input tokens spent on tool definitions: all tools vs top-k."""
        all_tokens = count_json_tokens(self.specs)
        picked = self.select(query, top_k)
        return {
            "all_tools": len(self.specs),
            "selected": [s["function"]["name"] for s in picked],
            "tool_tokens_all_est": all_tokens,
            "tool_tokens_selected_est": count_json_tokens(picked),
        }
