"""Module 02 helpers: pure logic for tool filtering and scoring. Standard library only (no strands).

The Strands hook that uses these lives in ``modules/02-tool-selection/semantic_hook.py``.
"""

from __future__ import annotations

from .tool_select import ToolSelector

NO_TOOL = "no tool called"


def query_from_messages(messages) -> str:
    """Text of the LAST user message in a Strands-style message list (``[{"role", "content": [{"text"}]}]``).
    Returns "" when there is none (a hook then leaves the tools untouched)."""
    for m in reversed(messages or []):
        if m.get("role") == "user":
            text = "".join(b.get("text", "") for b in m.get("content", []) if isinstance(b, dict))
            if text:
                return text
    return ""


def top_names(selector: ToolSelector, query: str, top_k: int = 3) -> list[str]:
    return [s["function"]["name"] for s in selector.select(query, top_k)]


def recall_at_k(selector: ToolSelector, questions, top_k: int = 3) -> tuple[int, int]:
    """(hits, total): how often the expected tool is inside the top-k for ``questions`` = [(text, expected)]."""
    hits = sum(expected in top_names(selector, q, top_k) for q, expected in questions)
    return hits, len(questions)


def tool_called(tool_names: list[str]) -> str:
    """The first tool the agent called, or NO_TOOL."""
    return tool_names[0] if tool_names else NO_TOOL


def is_correct(tool_names: list[str], expected: str) -> bool:
    """Correct = the FIRST tool called is the expected one. Calling the right tool after a wrong one does not count."""
    return bool(tool_names) and tool_names[0] == expected


def summarize_rows(rows: list[dict]) -> dict:
    """Per variant and per question set: n, correct, mean total tokens (rows come from the live run).
    ``total_tokens`` may be missing/None when a provider reports no usage; those rows are left out of the mean."""
    out: dict[str, dict] = {}
    for variant in dict.fromkeys(r["variant"] for r in rows):
        out[variant] = {}
        for qset in ("all", *dict.fromkeys(r["set"] for r in rows)):
            sel = [r for r in rows if r["variant"] == variant and (qset == "all" or r["set"] == qset)]
            toks = [r["totalTokens"] for r in sel if r.get("totalTokens")]
            out[variant][qset] = {
                "n": len(sel),
                "correct": sum(1 for r in sel if r["correct"]),
                "no_tool_called": sum(1 for r in sel if r["tool_called"] == NO_TOOL),
                "mean_total_tokens": (sum(toks) / len(toks)) if toks else None,
            }
    return out


def invocation_usage(agent) -> dict:
    """MEASURED usage of the LAST invocation of a (long-lived) Strands agent.

    ``result.metrics.accumulated_usage`` keeps growing across calls on the same agent object, so it cannot be
    used per request. ``event_loop_metrics.latest_agent_invocation`` holds this request's usage and cycles."""
    inv = agent.event_loop_metrics.latest_agent_invocation
    if inv is None:
        return {"inputTokens": 0, "outputTokens": 0, "totalTokens": 0, "cycles": 0}
    u = inv.usage
    return {"inputTokens": u.get("inputTokens", 0), "outputTokens": u.get("outputTokens", 0),
            "totalTokens": u.get("totalTokens", 0), "cycles": len(inv.cycles)}
