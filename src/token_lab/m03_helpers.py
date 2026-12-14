"""Module 03 helpers, standard library only: read what an agent run did from its message history, and
grade a final answer. No network, no model.

``messages`` is the Strands ``agent.messages`` list (dicts with ``role`` and ``content`` blocks that hold
``toolUse`` or ``toolResult``). Completeness checks are HEURISTICS on the answer text, stated as such in
every record that uses them.
"""

from __future__ import annotations

import re
import statistics

BLOCK_MARKERS = ("BLOCKED:", "DO NOT CALL THIS TOOL ANYMORE")


def _results(messages):
    for msg in messages:
        for block in msg.get("content", []):
            if "toolResult" in block:
                tr = block["toolResult"]
                text = " ".join(c.get("text", "") for c in tr.get("content", []) if isinstance(c, dict))
                yield tr.get("toolUseId"), text


def tool_calls(messages) -> list[tuple[str, dict]]:
    """Every tool call the MODEL asked for, executed or not, in order."""
    return [
        (b["toolUse"]["name"], b["toolUse"].get("input", {}))
        for m in messages for b in m.get("content", []) if "toolUse" in b
    ]


def is_blocked_text(text: str) -> bool:
    return any(text.lstrip().startswith(mk) or mk in text for mk in BLOCK_MARKERS)


def executed_vs_blocked(messages) -> dict:
    """Split the calls the model asked for into those that ran and those a hook cancelled."""
    texts = [t for _, t in _results(messages)]
    blocked = sum(1 for t in texts if is_blocked_text(t))
    return {"requested": len(tool_calls(messages)), "executed": len(texts) - blocked, "blocked": blocked}


def tool_result_texts(messages, executed_only: bool = True) -> list[str]:
    return [t for _, t in _results(messages) if not (executed_only and is_blocked_text(t))]


# ── completeness of the final answer (heuristics) ────────────────────

_DOLLAR = re.compile(r"\$\s?\d[\d,]*")


def price_answer_complete(answer: str) -> bool:
    """Flight + hotel query: the answer names a flight and a hotel and gives at least two dollar figures."""
    a = answer.lower()
    return "flight" in a and "hotel" in a and len(set(_DOLLAR.findall(answer))) >= 2


def booking_answer_complete(answer: str, results: list[str]) -> bool:
    """Booking query: every SUCCESS is reported (code or the word confirmed/success), and every FAILED result is reported."""
    ok = bool(results)
    low = answer.lower()
    for r in results:
        if r.startswith("SUCCESS"):
            m = re.search(r"\b(FL|HT)\d{5}\b", r)
            ok = ok and ((bool(m) and m.group(0) in answer) or "confirm" in low or "success" in low)
        elif r.startswith("FAILED"):
            ok = ok and any(w in low for w in ("fail", "unavailable", "fully booked", "no seats", "unable", "could not", "couldn't"))
    return ok


def dollar_figures(texts) -> set[str]:
    return {m.replace(" ", "") for t in texts for m in _DOLLAR.findall(t)}


def cities_covered(answer: str, cities: list[str], grounded: set[str] | None = None) -> list[str]:
    """Cities whose name shares a block (markdown section, line or sentence) with a dollar figure.
    If ``grounded`` is given (dollar figures from executed tool results), the figure must be one of them,
    so a made-up or advisory "$500" does not count."""
    has_headings = bool(re.search(r"^\s*#{1,6}\s", answer, re.M))
    blocks = re.split(r"\n(?=\s*#{1,6}\s)", answer) if has_headings else []  # markdown sections
    pieces = blocks + [p for line in answer.splitlines() for p in re.split(r"(?<=[.!?])\s+", line)]

    def has_price(p: str) -> bool:
        figs = {m.replace(" ", "") for m in _DOLLAR.findall(p)}
        return bool(figs & grounded) if grounded is not None else bool(figs)

    return [c for c in cities if any(c.lower() in p.lower() and has_price(p) for p in pieces)]


def summarize(rows: list[dict], keys=("executed", "blocked", "totalTokens")) -> dict:
    """Per-variant mean/min/max of numeric keys, grouped by ``row['variant']``."""
    out = {}
    for v in dict.fromkeys(r["variant"] for r in rows):
        sel = [r for r in rows if r["variant"] == v]
        out[v] = {"n": len(sel)}
        for k in keys:
            vals = [r[k] for r in sel]
            out[v][k] = {"mean": round(statistics.mean(vals), 1), "min": min(vals), "max": max(vals)}
        out[v]["complete"] = sum(1 for r in sel if r.get("complete"))
    return out
