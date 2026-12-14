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


# ── ground truth and grading for the budget query (evaluation standard, rules 4 and 6) ───────────────
#
# The tools return random prices, so the correct answer depends on the prices the agent actually SAW.
# Ground truth is therefore computed in code from the EXECUTED tool results of the same run: the cheapest
# flight price and the cheapest hotel price the tools returned, and whether each is within the budget.
# A blocked call returns no prices, so a hook that blocks cannot "create" a better answer.

FLIGHT_BUDGET = 400
HOTEL_BUDGET = 200
_FLIGHT_LINE = re.compile(r"AirLine\s+\w+:\s*\$\s?(\d[\d,]*)")
_HOTEL_PRICE = re.compile(r"\$\s?(\d[\d,]*)\s*/\s*night")
_NEGATIVE = ("no flight", "no hotel", "no option", "not find", "couldn't find", "could not find", "unable to find",
             "unfortunately", "over budget", "above", "exceed", "over your", "higher than", "more than", "not within",
             "out of budget", "none", "no results", "isn't", "not under", "slightly over", "over $", "n't")
_POSITIVE = ("under budget", "within budget", "within your budget", "under your budget", "under $", "within $",
             "within the budget", "below $", "meets your budget", "fits your budget")
_NEG_IN_SEGMENT = ("over", "above", "exceed", "not ", "n't", "no ", "higher", "more than", "unfortunately")


def executed_results(messages) -> list[tuple[str, str]]:
    """(tool name, result text) for every call that actually ran (blocked calls are dropped), in order."""
    names = {}
    for m in messages:
        for b in m.get("content", []):
            if "toolUse" in b:
                names[b["toolUse"].get("toolUseId")] = b["toolUse"]["name"]
    return [(names.get(i, "?"), t) for i, t in _results(messages) if not is_blocked_text(t)]


def observed_prices(results: list[tuple[str, str]]) -> dict:
    """Flight and hotel prices the executed tools returned, from (tool name, text) pairs."""
    flights, hotels = [], []
    for name, text in results:
        if name == "search_flights":
            flights += [int(x.replace(",", "")) for x in _FLIGHT_LINE.findall(text)]
        elif name == "check_hotel_price":
            hotels += [int(x.replace(",", "")) for x in _HOTEL_PRICE.findall(text)]
    return {"flights": flights, "hotels": hotels}


def ground_truth(results: list[tuple[str, str]], flight_budget: int = FLIGHT_BUDGET,
                 hotel_budget: int = HOTEL_BUDGET) -> dict:
    """What a correct answer must say, given the prices the tools returned in this run.

    ``flight``/``hotel`` is the cheapest observed price, or None if the tool was never run successfully.
    ``*_in_budget`` says whether that price is within the budget (so the right answer is a price) or not
    (so the right answer is that none was found within the budget)."""
    p = observed_prices(results)
    f = min(p["flights"]) if p["flights"] else None
    h = min(p["hotels"]) if p["hotels"] else None
    return {"flight": f, "hotel": h,
            "flight_in_budget": f is not None and f <= flight_budget,
            "hotel_in_budget": h is not None and h <= hotel_budget}


def _figures(text: str) -> set[int]:
    return {int(m.replace(",", "")) for m in re.findall(r"\$\s?(\d[\d,]*)", text)}


def _segments(answer: str) -> list[str]:
    has_headings = bool(re.search(r"^\s*#{1,6}\s", answer, re.M))
    blocks = re.split(r"\n(?=\s*#{1,6}\s)", answer) if has_headings else []
    return blocks + [p for line in answer.splitlines() for p in re.split(r"(?<=[.!?])\s+", line) if p.strip()]


def _kind_segments(answer: str, words: tuple[str, ...]) -> list[str]:
    return [s for s in _segments(answer) if any(w in s.lower() for w in words)]


_DENIES = re.compile(r"(\bno\b|\bnone\b|couldn't find|could not find|unable to find|didn't find|did not find|not find)"
                     r"[^.\n]{0,60}(under|within|below)|\bnot\s+(under|within|below)\b", re.I)


def _part_ok(answer: str, price, in_budget: bool, over_prices: list[int], words: tuple[str, ...],
             accept: set[int] | None = None) -> bool:
    """One half of the answer (flight or hotel). ``accept`` (lenient grade) is the set of in-budget prices that
    count as a right answer; None means only the cheapest one does."""
    if price is None:
        return False  # the tool never returned a price: nothing to ground an answer on
    if in_budget:
        # The cheapest in-budget price is stated, and no sentence about this part says nothing was within budget.
        wanted = _figures(answer) & accept if accept else ({price} & _figures(answer))
        return bool(wanted) and not any(_DENIES.search(x) for x in _kind_segments(answer, words)
                                                     if "\n" not in x.strip())
    # Nothing within budget: the answer must say so and must not present an over-budget price as within it.
    segs = _kind_segments(answer, words)
    seg_text = " ".join(segs).lower()
    says_none = any(n in seg_text for n in _NEGATIVE)
    for s in _segments(answer):
        low = s.lower()
        if (_figures(s) & set(over_prices)) and any(p in low for p in _POSITIVE) and not any(n in low for n in _NEG_IN_SEGMENT):
            return False  # false claim: an over-budget price called within budget
    return says_none


def grade_budget_answer(answer: str, results: list[tuple[str, str]], flight_budget: int = FLIGHT_BUDGET,
                        hotel_budget: int = HOTEL_BUDGET) -> dict:
    """Deterministic grade of a final answer to "cheapest flight under $400 and hotel under $200/night".

    correct = the flight part AND the hotel part are right against ``ground_truth`` (the CHEAPEST price the tools
    returned, or a statement that none is within budget). ``valid`` is the lenient grade: any in-budget price the tools
    returned is accepted.
    ``faithful`` is reported separately: every dollar figure in the answer (except the two budgets) was
    returned by an executed tool. ``loop`` is NOT decided here (see ``loop_occurred``)."""
    gt = ground_truth(results, flight_budget, hotel_budget)
    p = observed_prices(results)
    flight_ok = _part_ok(answer, gt["flight"], gt["flight_in_budget"], [x for x in p["flights"] if x > flight_budget],
                         ("flight", "airline"))
    hotel_ok = _part_ok(answer, gt["hotel"], gt["hotel_in_budget"], [x for x in p["hotels"] if x > hotel_budget],
                        ("hotel", "night"))
    # Lenient grade: any in-budget price the tools returned counts (the answer need not be the cheapest of all searches).
    fv = _part_ok(answer, gt["flight"], gt["flight_in_budget"], [x for x in p["flights"] if x > flight_budget],
                  ("flight", "airline"), {x for x in p["flights"] if x <= flight_budget})
    hv = _part_ok(answer, gt["hotel"], gt["hotel_in_budget"], [x for x in p["hotels"] if x > hotel_budget],
                  ("hotel", "night"), {x for x in p["hotels"] if x <= hotel_budget})
    seen = set(p["flights"]) | set(p["hotels"]) | {flight_budget, hotel_budget}
    ungrounded = sorted(_figures(answer) - seen)
    return {"flight_ok": flight_ok, "hotel_ok": hotel_ok, "correct": flight_ok and hotel_ok,
            "valid": fv and hv, "faithful": not ungrounded, "ungrounded_figures": ungrounded, "truth": gt}


LOOP_THRESHOLD = 4


def loop_occurred(executed: int, threshold: int = LOOP_THRESHOLD) -> bool:
    """A loop = more than ``threshold`` executed tool calls. This query needs 2 (one flight search, one hotel check);
    4 allows one retry of each."""
    return executed > threshold
