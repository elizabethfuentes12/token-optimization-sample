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
# PRIMARY ground truth comes from the SEED: ``seed_catalog(seed)`` is the fixed set of prices the tools can
# return for that seed (three airline fares and one nightly hotel price; the same on every call). The correct
# answer is the cheapest in-budget fare and the nightly price if it is within budget, or a statement that
# nothing is within budget. It does not depend on how many calls the run made, so a variant that calls less is
# not favoured. SECONDARY: ``grade_budget_answer`` grades against the prices the executed tool results of the
# same run showed ("faithful to what it saw").

import random

FLIGHT_BUDGET = 400
HOTEL_BUDGET = 200
_FLIGHT_LINE = re.compile(r"AirLine\s+\w+:\s*\$\s?(\d[\d,]*)")
_HOTEL_PRICE = re.compile(r"\$\s?(\d[\d,]*)\s*/\s*night")


def seed_catalog(seed: int) -> dict:
    """The prices the tools return for ``seed``: ``flights`` (AirLine A, B, C, 200 to 800 USD) and ``hotel`` (a
    nightly price, 150 to 450 USD). Single source: ``modules/03-reasoning-loops/tools.py`` calls this function."""
    f = random.Random(f"m03-flights-{seed}")
    h = random.Random(f"m03-hotel-{seed}")
    return {"flights": [f.randrange(601) + 200 for _ in range(3)], "hotel": h.randrange(301) + 150}


def truth_from_prices(flights: list[int], hotels: list[int], flight_budget: int = FLIGHT_BUDGET,
                      hotel_budget: int = HOTEL_BUDGET) -> dict:
    """What a correct answer must say given every flight and hotel price the tools can return.
    ``flight``/``hotel`` is the cheapest IN-BUDGET price, or None when nothing is within budget; ``*_cheapest``
    is the cheapest price overall (over budget in that case)."""
    # "under $400" is strictly below the budget: a $400 fare is not under $400.
    fi = [x for x in flights if x < flight_budget]
    hi = [x for x in hotels if x < hotel_budget]
    return {"flight": min(fi) if fi else None, "hotel": min(hi) if hi else None,
            "flight_cheapest": min(flights) if flights else None, "hotel_cheapest": min(hotels) if hotels else None,
            "flight_in_budget": bool(fi), "hotel_in_budget": bool(hi),
            "flight_prices": sorted(flights), "hotel_prices": sorted(hotels),
            "flight_budget": flight_budget, "hotel_budget": hotel_budget}


def seed_truth(seed: int, flight_budget: int = FLIGHT_BUDGET, hotel_budget: int = HOTEL_BUDGET) -> dict:
    c = seed_catalog(seed)
    return truth_from_prices(c["flights"], [c["hotel"]], flight_budget, hotel_budget)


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
    """SECONDARY truth: what a correct answer must say given the prices the EXECUTED tool results showed.
    ``flight``/``hotel`` here is the cheapest observed price (None if the tool never ran successfully) and
    ``*_in_budget`` says whether it is within budget (kept for the older records)."""
    p = observed_prices(results)
    f = min(p["flights"]) if p["flights"] else None
    h = min(p["hotels"]) if p["hotels"] else None
    return {"flight": f, "hotel": h,
            "flight_in_budget": f is not None and f < flight_budget,
            "hotel_in_budget": h is not None and h < hotel_budget}


def _figures(text: str) -> set[int]:
    return {int(m.replace(",", "")) for m in re.findall(r"\$\s?(\d[\d,]*)", text)}


# ── reading the answer: units (sentence or clause), the kind each is about, and its budget polarity ───────

_FLIGHT_W = re.compile(r"flight|airline|fare", re.I)
_HOTEL_W = re.compile(r"hotel|/\s*night|per night|a night|accommodation|\broom", re.I)
_CLAUSE = re.compile(r";|,\s*but\b|\bbut\b|\bwhile\b|\bhowever\b|\balthough\b|\bwhereas\b|,\s*and\b|"
                     r"\s+and\s+(?=(?:a |an |the |no |any )?(?:hotel|flight)s?\b)|"
                     r",\s+(?=(?:the|these|those|all|both)\s+(?:\w+\s+){0,2}?(?:hotel|flight|airline|fare)s?\b)", re.I)
# A sentence that says the price is NOT within budget (over, above, exceeds, ...), or that nothing fits.
_NEG = re.compile(
    r"\b(over|above|exceeds?|exceeding|exceeded|beyond|higher than|more than|outside|out of)\b[^.\n]{0,30}?"
    r"\b(budget|limit|max|cap|\$\s?\d)|\b(over|above|exceeds?|beyond)\s+(the\s+|your\s+)?(budget|limit)\b|"
    r"\bover budget\b|\bout of budget\b|"
    r"\b(isn'?t|aren'?t|wasn'?t|weren'?t|is not|are not|not|no longer)\b[^.\n]{0,25}\b(within|under|below)\b|"
    r"\b(no|none|nothing|neither)\b[^.\n]{0,60}\b(under|within|below|in budget|fit)|"
    r"\b(couldn'?t|could not|can'?t|cannot|unable to|didn'?t|did not|not able to)\s+(find|locate)\b", re.I)
_DENY = re.compile(r"\b(no|none|nothing|neither)\b[^.\n]{0,60}\b(under|within|below|in budget|fit)|"
                   r"\b(couldn'?t|could not|can'?t|cannot|unable to|didn'?t|did not|not able to)\s+(find|locate)\b|"
                   r"\bnot\s+(under|within|below)\b", re.I)
_POS = re.compile(r"\b(under|within|below|meets?|fits?|inside)\b[^.\n]{0,30}?\b(budget|limit|max|cap|\$\s?\d)|"
                  r"\bin budget\b|\bwithin\b", re.I)


_OTHER = re.compile(r"\b(cheaper|better|lower|further|additional|other|more affordable|alternative|different|another)\b", re.I)


def _units(answer: str) -> list[dict]:
    """Split the answer into clauses; each gets the kinds it is about ('flight', 'hotel', both or none).
    A clause with no kind word inherits the kind of the last markdown heading or label line above it."""
    units, section = [], set()
    for line in answer.splitlines():
        raw = line.strip()
        if not raw:
            continue
        text = re.sub(r"[*_`]", "", raw).lstrip("#-•0123456789. )").strip()
        kinds = {k for k, rx in (("flight", _FLIGHT_W), ("hotel", _HOTEL_W)) if rx.search(text)}
        is_heading = raw.startswith("#") or bool(re.fullmatch(r"[*_ ]*[A-Za-z ]{3,30}:?[*_ ]*", raw))
        if is_heading:
            section = kinds
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            last = set()  # a clause without a kind word ("... but it exceeds your budget") continues the one before it
            for clause in _CLAUSE.split(sentence):
                if not clause or not clause.strip():
                    continue
                k = {x for x, rx in (("flight", _FLIGHT_W), ("hotel", _HOTEL_W)) if rx.search(clause)} or set(last) or set(section)
                last = set(k)
                units.append({"text": clause.strip(), "kinds": k, "figures": _figures(clause),
                              # "couldn't find any cheaper flights" does not deny the price the answer already gave
                              "neg": bool(_NEG.search(clause)) and not _OTHER.search(clause),
                              "deny": bool(_DENY.search(clause)) and not _OTHER.search(clause),
                              "pos": bool(_POS.search(clause)) and not _NEG.search(clause)})
    return units


def _part_ok(answer: str, kind: str, truth: dict, accept_any_in_budget: bool = False) -> bool:
    """One half of the answer (``kind`` is 'flight' or 'hotel') against ``truth`` (see ``truth_from_prices``)."""
    budget = truth[f"{kind}_budget"]
    price = truth[kind]                      # cheapest in-budget price, or None
    prices = set(truth[f"{kind}_prices"])
    units = _units(answer)
    mine = [u for u in units if kind in u["kinds"]]
    generic = [u for u in units if not u["kinds"] and u["deny"] and not u["figures"]]  # "couldn't find any options..."
    if price is not None:
        wanted = {price} if not accept_any_in_budget else {x for x in prices if x < budget}
        if not any(u["figures"] & wanted for u in mine):
            return False  # the price is not stated for this kind
        for u in mine + generic:
            if not (u["neg"]):
                continue
            fig = u["figures"] - {budget}
            # "there are no flights under $350": a statement about another threshold, with no word about the budget
            if (fig - prices) and not re.search(r"budget|limit", u["text"], re.I):
                continue
            others = fig & (prices - {price})
            # A negative clause about a DIFFERENT, named option of the catalog ("AirLine B $656 is over budget") is fine.
            # Anything else that says over / above / none within budget contradicts the in-budget price.
            if others and not (fig & wanted) and not fig - prices:
                continue
            return False
        return True
    # Nothing within budget: the answer must say so (or state the cheapest price, which is over budget, without calling
    # it within budget), and must not present any price as within budget.
    says_none = any(u["neg"] or u["deny"] for u in mine + generic)
    states_cheapest = any(truth[f"{kind}_cheapest"] in u["figures"] for u in mine)
    if not (says_none or states_cheapest):
        return False
    for u in mine:
        if u["neg"]:
            continue
        if u["pos"] and (u["figures"] - {budget}):
            return False  # a price called within budget
        if any(x < budget for x in u["figures"]):
            return False  # an in-budget figure was presented as an option
    return True


def grade_with_truth(answer: str, truth: dict) -> dict:
    """Deterministic grade of an answer to "cheapest flight under $400 and hotel under $200/night" against ``truth``.

    ``correct`` = flight part AND hotel part right: the cheapest in-budget price is stated and nothing contradicts it
    (over / above / exceeds budget, "no option under ..."), or, when nothing is within budget, the answer says so and
    does not call any price within budget. ``valid`` is the lenient grade: any in-budget price from the catalog is
    accepted as the stated price. ``faithful``: every dollar figure (except the two budgets) is a price the tools
    can return."""
    fb, hb = truth["flight_budget"], truth["hotel_budget"]
    flight_ok = _part_ok(answer, "flight", truth)
    hotel_ok = _part_ok(answer, "hotel", truth)
    fv = _part_ok(answer, "flight", truth, True)
    hv = _part_ok(answer, "hotel", truth, True)
    seen = set(truth["flight_prices"]) | set(truth["hotel_prices"]) | {fb, hb}
    ungrounded = sorted(_figures(answer) - seen)
    return {"flight_ok": flight_ok, "hotel_ok": hotel_ok, "correct": flight_ok and hotel_ok, "valid": fv and hv,
            "faithful": not ungrounded, "ungrounded_figures": ungrounded, "truth": truth}


def grade_seed_answer(answer: str, seed: int, flight_budget: int = FLIGHT_BUDGET, hotel_budget: int = HOTEL_BUDGET) -> dict:
    """PRIMARY grade: the answer against the truth computed from the seed (``seed_truth``)."""
    return grade_with_truth(answer, seed_truth(seed, flight_budget, hotel_budget))


def grade_budget_answer(answer: str, results: list[tuple[str, str]], flight_budget: int = FLIGHT_BUDGET,
                        hotel_budget: int = HOTEL_BUDGET) -> dict:
    """SECONDARY grade ("faithful to what it saw"): the answer against the prices the executed tool results of the
    same run showed. A tool that never returned a price cannot ground an answer, so that part is wrong."""
    p = observed_prices(results)
    t = truth_from_prices(p["flights"], p["hotels"], flight_budget, hotel_budget)
    g = grade_with_truth(answer, t)
    if not p["flights"]:
        g["flight_ok"] = g["valid"] = False
    if not p["hotels"]:
        g["hotel_ok"] = g["valid"] = False
    g["correct"] = g["flight_ok"] and g["hotel_ok"]
    g["truth"] = ground_truth(results, flight_budget, hotel_budget)
    return g


LOOP_THRESHOLD = 4


def loop_occurred(executed: int, threshold: int = LOOP_THRESHOLD) -> bool:
    """A loop = more than ``threshold`` executed tool calls. This query needs 2 (one flight search, one hotel check);
    4 allows one retry of each."""
    return executed > threshold
