"""Token counting and usage helpers.

Two kinds of numbers appear in this tutorial and they must never be mixed up:

* MEASURED: what the provider reports in ``result.metrics.accumulated_usage``.
* ESTIMATED: what ``count_tokens`` returns before any call (tiktoken when available,
  otherwise a rough ``len(text) / 4`` rule). Always label estimates as estimates.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

_ENCODER = None
_ENCODER_TRIED = False


def _get_encoder():
    """Load a tiktoken encoder once. tiktoken downloads its vocabulary on first use,
    so on an offline machine this returns None and we fall back to the chars/4 rule."""
    global _ENCODER, _ENCODER_TRIED
    if not _ENCODER_TRIED:
        _ENCODER_TRIED = True
        try:
            import tiktoken

            _ENCODER = tiktoken.get_encoding("o200k_base")
        except Exception:  # missing package or no network for the vocabulary download
            _ENCODER = None
    return _ENCODER


def count_tokens(text: str) -> int:
    """Estimate the number of tokens in ``text``."""
    enc = _get_encoder()
    if enc is not None:
        return len(enc.encode(text))
    return max(1, len(text) // 4)


def counter_name() -> str:
    return "tiktoken o200k_base" if _get_encoder() is not None else "estimate: chars / 4"


def count_json_tokens(obj) -> int:
    return count_tokens(json.dumps(obj, ensure_ascii=False))


def usage_from_result(result) -> dict:
    """Pull MEASURED usage out of a Strands ``AgentResult``. Returns zeros if the provider
    did not report usage."""
    metrics = getattr(result, "metrics", None)
    if not metrics:
        return {"inputTokens": 0, "outputTokens": 0, "totalTokens": 0, "cycles": 0}
    usage = metrics.accumulated_usage
    summary = metrics.get_summary()
    return {
        "inputTokens": usage.get("inputTokens", 0),
        "outputTokens": usage.get("outputTokens", 0),
        "totalTokens": usage.get("totalTokens", 0),
        "cycles": summary.get("total_cycles", 0),
    }


@dataclass
class TokenLedger:
    """Collects measured runs so a notebook can print one comparison table at the end."""

    rows: list[dict] = field(default_factory=list)

    def add(self, label: str, result=None, **extra) -> dict:
        row = {"label": label, **(usage_from_result(result) if result is not None else {}), **extra}
        self.rows.append(row)
        return row

    def table(self, baseline: str | None = None) -> str:
        if not self.rows:
            return "(no runs recorded)"
        base = next((r for r in self.rows if r["label"] == baseline), self.rows[0])
        lines = [f"{'Run':<34}{'Input':>9}{'Output':>9}{'Total':>9}{'vs base':>10}"]
        lines.append("-" * 71)
        for r in self.rows:
            total = r.get("totalTokens", 0)
            ratio = f"{base.get('totalTokens', 0) / total:.1f}x" if total else "n/a"
            lines.append(
                f"{r['label']:<34}{r.get('inputTokens', 0):>9,}{r.get('outputTokens', 0):>9,}{total:>9,}{ratio:>10}"
            )
        return "\n".join(lines)


def usage_or_estimate(result, estimated_tokens: int) -> dict:
    """Return the number to PRINT for a run: the server-reported total when the provider gave one,
    otherwise the caller's chars/4 estimate. ``source`` says which, so the two are never confused."""
    usage = usage_from_result(result) if result is not None else {"totalTokens": 0}
    if usage.get("totalTokens", 0) > 0:
        return {**usage, "tokens": usage["totalTokens"], "source": "server-reported"}
    return {**usage, "tokens": estimated_tokens, "source": "estimate (chars/4): server reported no usage"}
