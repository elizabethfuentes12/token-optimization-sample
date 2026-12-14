"""HELD-OUT routing set (module 07): 48 requests written BEFORE any router was run on them.

Written by the tutorial's author-assistant, NOT reviewed by the repository owner yet (labels pending owner review).
No router rule, prompt or threshold was changed after seeing results on this set. Two things WERE changed after
seeing results, and the record discloses both: H06's wording (it now asks for the offer_id the grader requires) and
the grader (v2, H32: "overall" and "fewest_stops" must commit to one offer id). H20 has the same defect as H06 (its
request does not ask for offer ids, the grader requires them) and is NOT fixed; see README.md. The labeling rubric is in
README.md ("Labeling rubric"); in one line:

    small = one request to one tool or lookup whose arguments are all in the request, answer is one fact read from it.
    large = needs two or more dependent calls or lookups, or a comparison/ranking/aggregation across results,
            or open-ended analysis, design or writing.

36 requests are CHECKABLE (flight data of module 05, graded in code, used for the real small-to-large branch):
18 small and 18 large. 12 are not checkable (other domains): 6 small and 6 large, used for routing accuracy only.
"""

from __future__ import annotations

import re

# (origin, destination, date): the module 05 seeded flight data is generated from this triple
R = {
    1: ("JFK", "MIA", "2030-01-21"), 2: ("BOS", "ORD", "2030-02-03"), 3: ("LAX", "SEA", "2030-02-17"),
    4: ("DEN", "ATL", "2030-03-09"), 5: ("SFO", "DFW", "2030-03-22"), 6: ("MEX", "LAX", "2030-04-05"),
    7: ("LHR", "JFK", "2030-04-18"), 8: ("ORD", "DEN", "2030-05-02"), 9: ("MIA", "BOS", "2030-05-27"),
    10: ("SEA", "SFO", "2030-06-11"), 11: ("ATL", "JFK", "2030-06-30"), 12: ("DFW", "MEX", "2030-07-14"),
    13: ("JFK", "LHR", "2030-07-29"), 14: ("LAX", "ORD", "2030-08-08"), 15: ("BOS", "MIA", "2030-08-23"),
    16: ("DEN", "SEA", "2030-09-12"), 17: ("SFO", "ATL", "2030-09-26"), 18: ("MIA", "DFW", "2030-10-10"),
    19: ("ORD", "LAX", "2030-10-25"), 20: ("JFK", "BOS", "2030-11-07"), 21: ("SEA", "MEX", "2030-11-19"),
    22: ("ATL", "LHR", "2030-12-03"), 23: ("DFW", "DEN", "2030-12-15"), 24: ("LAX", "JFK", "2030-12-28"),
    25: ("MIA", "SFO", "2031-01-11"), 26: ("BOS", "SEA", "2031-01-24"), 27: ("ORD", "MIA", "2031-02-06"),
    28: ("MEX", "JFK", "2031-02-20"), 29: ("DEN", "LAX", "2031-03-04"), 30: ("LHR", "ATL", "2031-03-18"),
    31: ("SEA", "ORD", "2031-04-01"), 32: ("DFW", "BOS", "2031-04-15"), 33: ("JFK", "SFO", "2031-04-29"),
    34: ("ATL", "DEN", "2031-05-13"), 35: ("SFO", "MEX", "2031-05-27"), 36: ("MIA", "LHR", "2031-06-10"),
}


H06_ORIGINAL_TEXT = "Could you look up flights MEX to LAX on 2030-04-05 and tell me which offer is the cheapest, with its price?"


def _r(k):
    o, d, dt = R[k]
    return f"{o} to {d} on {dt}"


# kind -> (label, routes used, request text). Phrasing is varied by hand.
CHECKABLE = [
    # small: cheapest offer id and price (8)
    ("H01", "small", "cheapest", (1,), f"Find the cheapest flight {_r(1)} and give me its offer_id and its price."),
    ("H02", "small", "cheapest", (2,), f"I need the cheapest option {_r(2)}. Offer id and price, please."),
    ("H03", "small", "cheapest", (3,), f"What is the lowest fare {_r(3)}? Include the offer_id."),
    ("H04", "small", "cheapest", (4,), f"Search {_r(4)} and report the offer_id and price of the cheapest result."),
    ("H05", "small", "cheapest", (5,), f"Cheapest {_r(5)}: offer_id and price?"),
    # H06 was changed AFTER the first run (grader required an offer id the request never asked for). The first wording is kept in
# H06_ORIGINAL_TEXT; the record reports results with and without the change.
("H06", "small", "cheapest", (6,), f"Could you look up flights {_r(6)} and tell me which offer is the cheapest, with its offer_id and price?"),
    ("H07", "small", "cheapest", (7,), f"Give me the offer_id and the price of the least expensive flight {_r(7)}."),
    ("H08", "small", "cheapest", (8,), f"Quick lookup: the cheapest flight {_r(8)}, with offer_id and price."),
    # small: airline of the cheapest offer (5)
    ("H09", "small", "airline", (9,), f"Which airline operates the cheapest flight {_r(9)}?"),
    ("H10", "small", "airline", (10,), f"Tell me the airline of the cheapest offer {_r(10)}."),
    ("H11", "small", "airline", (11,), f"Who flies the cheapest option {_r(11)}?"),
    ("H12", "small", "airline", (12,), f"Look up {_r(12)} and name the airline of the lowest-priced offer."),
    ("H13", "small", "airline", (13,), f"What carrier has the cheapest fare {_r(13)}?"),
    # small: departure time of the cheapest offer (5)
    ("H14", "small", "departure", (14,), f"At what time does the cheapest flight {_r(14)} depart?"),
    ("H15", "small", "departure", (15,), f"Departure time of the cheapest offer {_r(15)}?"),
    ("H16", "small", "departure", (16,), f"When does the lowest-priced flight {_r(16)} leave? Give me the time."),
    ("H17", "small", "departure", (17,), f"Check {_r(17)} and tell me the departure time of the cheapest one."),
    ("H18", "small", "departure", (18,), f"What is the departure time for the cheapest flight {_r(18)}?"),
    # large: both cheapest ids and their total (5)
    ("H19", "large", "total", (19, 20), f"I want to fly {_r(19)} and then {_r(20)}. Find the cheapest flight for each leg and give both offer_ids and the total price of the two."),
    ("H20", "large", "total", (21, 22), f"Price out a two-leg trip: {_r(21)}, then {_r(22)}. Cheapest offer for each leg, plus what the pair costs together."),
    ("H21", "large", "total", (23, 24), f"Get the cheapest flights for {_r(23)} and for {_r(24)}. Report each offer_id and add the two prices."),
    ("H22", "large", "total", (25, 26), f"For my trip I need {_r(25)} and also {_r(26)}. Give the cheapest offer_id of each and the combined cost."),
    ("H23", "large", "total", (27, 28), f"Cheapest flight {_r(27)} plus cheapest flight {_r(28)}: list both offer_ids and the sum of their prices."),
    # large: of the three cheapest offers, fewest stops (5)
    ("H24", "large", "fewest_stops", (1,), f"Among the three cheapest offers {_r(1)}, which has the fewest stops (ties go to the cheaper one)? Explain the trade-off and give its offer_id."),
    ("H25", "large", "fewest_stops", (2,), f"Look at the three lowest fares {_r(2)} and choose the one with the fewest stops, breaking ties by price. Justify the choice and give the offer_id."),
    ("H26", "large", "fewest_stops", (3,), f"From the three cheapest flights {_r(3)}, pick the most direct (cheaper wins a tie), say why, and include the offer_id."),
    ("H27", "large", "fewest_stops", (4,), f"Compare the three cheapest options {_r(4)} by number of stops and recommend one with its offer_id. If stops tie, take the cheaper."),
    ("H28", "large", "fewest_stops", (5,), f"Rank the three cheapest offers {_r(5)} by stops, cheaper first on ties, and tell me the offer_id of the winner and why."),
    # large: overall cheapest of three routes (4)
    ("H29", "large", "overall", (29, 30, 31), f"Check three routes ({_r(29)}; {_r(30)}; {_r(31)}) and tell me the offer_id of the cheapest flight among all of them."),
    ("H30", "large", "overall", (32, 33, 34), f"I can leave on any of these: {_r(32)}, {_r(33)} or {_r(34)}. Which single offer is the cheapest overall? Give its offer_id."),
    ("H31", "large", "overall", (35, 36, 1), f"Search {_r(35)}, {_r(36)} and {_r(1)}, rank the three routes by cheapest price and give the offer_id of the overall cheapest."),
    ("H32", "large", "overall", (2, 3, 4), f"Of the routes {_r(2)}, {_r(3)} and {_r(4)}, find the lowest fare in each and report the offer_id of the best one."),
    # large: price difference between the cheapest of two routes (4)
    ("H33", "large", "diff", (5, 6), f"How much more does the cheapest flight {_r(5)} cost than the cheapest flight {_r(6)}? Give the difference in USD (absolute value)."),
    ("H34", "large", "diff", (7, 8), f"Find the cheapest fare {_r(7)} and the cheapest fare {_r(8)} and tell me the price gap between them in USD."),
    ("H35", "large", "diff", (9, 10), f"What is the absolute price difference between the cheapest offer {_r(9)} and the cheapest offer {_r(10)}?"),
    ("H36", "large", "diff", (11, 12), f"Compare the lowest prices {_r(11)} and {_r(12)} and give me the difference in dollars."),
]

# Not checkable (other domains): routing accuracy only. (id, label, text)
OTHER = [
    ("H37", "small", "What is the capital of Peru?"),
    ("H38", "small", "Convert 250 GBP to USD using today's rate."),
    ("H39", "small", "Read the file config/settings.yaml and show me the value of timeout_seconds."),
    ("H40", "small", "What is the current status of order 88213?"),
    ("H41", "small", "Fetch the last 20 lines of the nginx error log on host web-03."),
    ("H42", "small", "Create a calendar event called Standup tomorrow at 9:30."),
    ("H43", "large", "Our checkout conversion fell 12% last month. Look at the funnel, the release log and the support tickets, figure out the most likely cause and propose what to test first."),
    ("H44", "large", "Write a migration plan to move our Postgres database to a new region with under five minutes of downtime, including rollback steps and a risk table."),
    ("H45", "large", "Read the three vendor contracts, find where their termination clauses disagree, and draft a summary for legal."),
    ("H46", "large", "Why did the nightly job fail on Tuesday and Thursday but not on the other days? Check logs, schedule and deploy history before answering."),
    ("H47", "large", "Design an evaluation for our support chatbot: pick metrics, sample size, labeling process and a plan to detect regressions."),
    ("H48", "large", "Review this 400-line pull request, list the correctness and security problems in order of severity and suggest fixes."),
]


def heldout() -> list[dict]:
    """All 48 requests: id, label, text, kind and routes (None for non-checkable)."""
    out = [{"id": i, "label": lab, "kind": kind, "routes": [R[k] for k in ks], "text": text, "checkable": True}
           for i, lab, kind, ks, text in CHECKABLE]
    out += [{"id": i, "label": lab, "kind": "other", "routes": None, "text": text, "checkable": False} for i, lab, text in OTHER]
    return out


# ------------------------------------------------------------------ graders (ground truth from the seeded module 05 data)

def _offers(route):
    from local_tools import _offers as offers  # module 05 (path set by the caller)
    return offers(*route)


def _cheapest(route):
    return min(_offers(route), key=lambda o: o["price_usd"])


def _fewest_stops_of_three(route):
    three = sorted(_offers(route), key=lambda o: o["price_usd"])[:3]
    return min(three, key=lambda o: (o["stops"], o["price_usd"]))


def _nums(answer: str) -> list[float]:
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", answer.replace(",", ""))]


def _has_number(answer: str, value: float) -> bool:
    return any(abs(x - value) < 0.005 for x in _nums(answer))


def _candidates_ids(kind, routes):
    if kind == "fewest_stops":
        return {o["offer_id"] for o in sorted(_offers(routes[0]), key=lambda o: o["price_usd"])[:3]}
    return {_cheapest(r)["offer_id"] for r in routes}


def _names_only(answer: str, winner: str, candidates: set[str]) -> bool:
    """STRICT id check: the answer must commit to the winner. The candidate ids named in the final paragraph (the
    conclusion) must be exactly {winner}; if the final paragraph names none, the whole answer must name only the winner.
    An answer that lists the best offer of every route without choosing one fails (the v1 grader passed it)."""
    paras = [p for p in re.split(r"\n\s*\n", answer.strip()) if p.strip()]
    last = paras[-1] if paras else answer
    found = {c for c in candidates if c in last} or {c for c in candidates if c in answer}
    return found == {winner}


def grade(request: dict, answer: str, lenient: bool = False) -> bool:
    """Deterministic grader for a checkable request (v2). Numbers must match to the cent. For "fewest_stops" and
    "overall" the answer must COMMIT to the right offer id (see ``_names_only``). ``lenient=True`` is the v1 grader
    (right id present anywhere), kept only to report how many outcomes the fix changed."""
    kind, routes = request["kind"], [tuple(r) for r in request["routes"]]
    if kind == "cheapest":
        t = _cheapest(routes[0])
        return t["offer_id"] in answer and _has_number(answer, t["price_usd"])
    if kind == "airline":
        t = _cheapest(routes[0])
        others = {o["airline"] for o in _offers(routes[0])} - {t["airline"]}
        return t["airline"] in answer and not any(a in answer for a in others)
    if kind == "departure":
        hhmm = _cheapest(routes[0])["departure"].split("T")[1]
        h, m = hhmm.split(":")
        return re.search(rf"(?<!\d)0?{int(h)}:{m}", answer) is not None
    if kind == "total":
        a, b = (_cheapest(r) for r in routes)
        return a["offer_id"] in answer and b["offer_id"] in answer and _has_number(answer, round(a["price_usd"] + b["price_usd"], 2))
    if kind == "fewest_stops":
        w = _fewest_stops_of_three(routes[0])["offer_id"]
        return (w in answer) if lenient else _names_only(answer, w, _candidates_ids(kind, routes))
    if kind == "overall":
        best = min((_cheapest(r) for r in routes), key=lambda o: o["price_usd"])
        return (best["offer_id"] in answer) if lenient else _names_only(answer, best["offer_id"], _candidates_ids(kind, routes))
    if kind == "diff":
        a, b = (_cheapest(r)["price_usd"] for r in routes)
        return _has_number(answer, round(abs(a - b), 2))
    raise ValueError(kind)
