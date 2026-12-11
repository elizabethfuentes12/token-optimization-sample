"""Memory Pointer Pattern, in pure Python (no LLM needed).

Idea (IBM Research, "Solving Context Window Overflow in AI Agents", arXiv 2511.22729):
a tool that returns a large payload should store it outside the model context and
hand back a short pointer. Later tools receive the pointer and read the data directly.

The Strands version of this lives in ``modules/01-context-overflow/tools.py`` and uses
``agent.state``. This class is the same idea without any framework so you can measure it
offline.
"""

from __future__ import annotations

import json

from .tokens import count_tokens


class PointerStore:
    def __init__(self, threshold_chars: int = 20_000):
        self.threshold_chars = threshold_chars
        self._data: dict[str, object] = {}

    def put(self, key: str, payload) -> str:
        """Return what the model should see: the payload itself if small, else a pointer line."""
        text = json.dumps(payload)
        if len(text) <= self.threshold_chars:
            return text
        self._data[key] = payload
        return f"Stored {len(text):,} bytes at pointer '{key}'. Pass this pointer to analysis tools."

    def get(self, key: str):
        if key not in self._data:
            raise KeyError(f"Invalid pointer '{key}'")
        return self._data[key]

    def savings(self, payload) -> dict:
        """Estimated tokens with and without the pointer (labelled estimates, not measurements)."""
        raw = count_tokens(json.dumps(payload))
        seen = count_tokens(self.put("__probe__", payload))
        self._data.pop("__probe__", None)
        return {"raw_tokens_est": raw, "pointer_tokens_est": seen, "ratio_est": round(raw / max(seen, 1), 1)}
