"""Deterministic travel tools for the capstone module. No API keys, no network.

The same two tools exist in a NAIVE form (return everything) and a LEAN form (return only what the
agent needs to decide). The data is generated from a fixed seed so every attendee sees the same payload.

Inspired by the travel agent in elizabethfuentes12/observability-for-agents-sample-for-aws
(01-agent-metrics), which used the Duffel sandbox API. This version is local so the tutorial works
with poor conference Wi-Fi and without third-party signups.
"""

import json
import random
import re

from strands import tool

_AIRLINES = ["Aero Norte", "Pacific Air", "Sol Jet", "Andes Wings", "Delta Verde", "Costa Air"]


def _offers(origin: str, destination: str, date: str, n: int = 12) -> list[dict]:
    rng = random.Random(f"{origin}-{destination}-{date}")
    out = []
    for i in range(n):
        price = round(rng.uniform(120, 480), 2)
        out.append({
            "offer_id": f"off_{i:03d}_{rng.randrange(10**8):08d}",
            "airline": rng.choice(_AIRLINES),
            "price_usd": price,
            "departure": f"{date}T{rng.randrange(5, 22):02d}:{rng.choice(['00', '15', '30', '45'])}",
            "duration_min": rng.randrange(95, 400),
            "stops": rng.choice([0, 0, 1, 2]),
            # Verbose fields a real API returns and an agent rarely needs:
            "fare_conditions": {"refundable": rng.choice([True, False]), "changes": "see airline policy " * 6},
            "segments": [{"carrier_code": "XX", "aircraft": "A320", "cabin": "economy", "legroom": "30 in"}] * 2,
            "baggage": {"checked": rng.randrange(0, 3), "carry_on": 1, "notes": "Fees vary by route and fare. " * 4},
            "legal": "Prices include taxes and carrier-imposed charges. Subject to change. " * 3,
        })
    return out


@tool
def search_flights_naive(origin: str, destination: str, date: str) -> str:
    """Search flights between two cities on a date. Returns every offer with all fields.

    Args:
        origin: IATA code, e.g. JFK
        destination: IATA code, e.g. MIA
        date: YYYY-MM-DD
    """
    return json.dumps(_offers(origin, destination, date), indent=2)


@tool
def search_flights_lean(origin: str, destination: str, date: str) -> str:
    """Search flights between two cities on a date. Returns the 3 cheapest offers, key fields only.

    Args:
        origin: IATA code, e.g. JFK
        destination: IATA code, e.g. MIA
        date: YYYY-MM-DD
    """
    best = sorted(_offers(origin, destination, date), key=lambda o: o["price_usd"])[:3]
    return json.dumps([{k: o[k] for k in ("offer_id", "airline", "price_usd", "departure", "duration_min", "stops")} for o in best])


@tool
def search_flights_cheapest(origin: str, destination: str, date: str) -> str:
    """Search flights between two cities on a date. Returns ONLY the single cheapest offer, key fields only.

    Args:
        origin: IATA code, e.g. JFK
        destination: IATA code, e.g. MIA
        date: YYYY-MM-DD
    """
    best = min(_offers(origin, destination, date), key=lambda o: o["price_usd"])
    return json.dumps([{k: best[k] for k in ("offer_id", "airline", "price_usd", "departure", "duration_min", "stops")}])


# The three variants compared in this module. Same data, same prompt; only the tool result changes.
# In `lean` and `cheapest` the choice of WHICH offers to return is made in Python (sorted / min), not by the model:
# that is the deterministic part of the harness. In `naive` the model has to find the minimum in 12 verbose offers.
VARIANTS = {"naive": search_flights_naive, "lean": search_flights_lean, "cheapest": search_flights_cheapest}


def cheapest_offer(origin: str, destination: str, date: str) -> dict:
    """Ground truth for the check: the cheapest seeded offer (id and price)."""
    return min(_offers(origin, destination, date), key=lambda o: o["price_usd"])


def cheapest_offer_id(origin: str, destination: str, date: str) -> str:
    """Ground truth for the check: the offer id the agent should pick."""
    return cheapest_offer(origin, destination, date)["offer_id"]


def check_answer(answer: str, route: tuple[str, str, str]) -> dict:
    """Check BOTH the offer id and the stated price against the seeded data.

    The price counts when some number in the answer equals the seeded price to the cent. An answer with the
    right id and a wrong price (a model that rounds or invents a price) is not correct.
    """
    truth = cheapest_offer(*route)
    id_ok = truth["offer_id"] in answer
    numbers = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", answer.replace(",", ""))]
    price_ok = any(abs(n - truth["price_usd"]) < 0.005 for n in numbers)
    return {"id_ok": id_ok, "price_ok": price_ok, "correct": id_ok and price_ok}


# ---------------------------------------------------------------------------------------------------
# Seeded family for the evaluation (docs/evaluation-standard.md): many independent offer sets, harder cases.
# The three tools below have the same names, docstrings and outputs as the ones above, but are bound to the
# offers of ONE trial, so a trial's ground truth is computed in Python from (seed, query).
# ---------------------------------------------------------------------------------------------------
_CITIES = ["JFK", "MIA", "LAX", "ORD", "SEA", "BOS", "DEN", "ATL", "SFO", "DFW", "MEX", "LHR"]
QUERY_KINDS = ("standard", "near_tie", "tie_or_trap")


def trial_spec(seed: int, query: int) -> dict:
    """One trial: a route, a kind of offer set, and the offers (with ground truth). Same input, same trial."""
    rng = random.Random(f"family-{seed}-{query}")
    origin, dest = rng.sample(_CITIES, 2)
    date = f"2030-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
    n = rng.randint(6, 24)
    offers = _offers(origin, dest, date, n)
    rng2 = random.Random(f"prices-{seed}-{query}")
    kind = QUERY_KINDS[query] if query < 2 else ("tie" if seed % 2 == 0 else "trap")
    # prices vary in digit count (85 to 1450) so "99.90" and "1,099.00" both occur
    prices = sorted({round(rng2.uniform(85, 1450), 2) for _ in range(n * 3)})
    rng2.shuffle(prices)
    prices = prices[:n]
    low = min(prices)
    order = sorted(range(n), key=lambda i: prices[i])
    if kind == "near_tie":                      # the two cheapest differ by one to fifty cents
        prices[order[1]] = round(low + rng2.choice([0.01, 0.05, 0.10, 0.50]), 2)
    elif kind == "tie":                         # two offers share the lowest price: either id is correct
        prices[order[1]] = low
    for o, p in zip(offers, prices):
        o["price_usd"] = p
    if kind == "trap":                          # a distractor currency field whose order differs from USD
        for o in offers:
            rate = rng2.uniform(0.55, 1.6)
            o["price_eur"] = round(o["price_usd"] * rate, 2)
            o["price_display"] = f"{o['price_usd']:,.2f} USD (alt: {o['price_eur']:,.2f} EUR)"
    best = min(o["price_usd"] for o in offers)
    return {"seed": seed, "query": query, "kind": kind, "route": (origin, dest, date), "n_offers": n, "offers": offers,
            "min_price": best, "acceptable_ids": [o["offer_id"] for o in offers if o["price_usd"] == best]}


def grade_cheapest(answer: str, spec: dict) -> dict:
    """Deterministic grader. Correct = the answer names an acceptable (cheapest) offer id, names NO other offer id
    of this trial, and states the cheapest price in USD to the cent. Listing every offer is therefore not correct."""
    ids = [o["offer_id"] for o in spec["offers"] if o["offer_id"] in answer]
    id_ok = bool(ids) and all(i in spec["acceptable_ids"] for i in ids)
    numbers = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", answer.replace(",", ""))]
    price_ok = any(abs(x - spec["min_price"]) < 0.005 for x in numbers)
    return {"id_ok": id_ok, "price_ok": price_ok, "correct": id_ok and price_ok}


_KEYS = ("offer_id", "airline", "price_usd", "departure", "duration_min", "stops")


def make_trial_tools(offers: list[dict]) -> dict:
    """The naive / lean / cheapest tools bound to this trial's offers (same names and docstrings as above)."""

    @tool
    def search_flights_naive(origin: str, destination: str, date: str) -> str:
        """Search flights between two cities on a date. Returns every offer with all fields.

        Args:
            origin: IATA code, e.g. JFK
            destination: IATA code, e.g. MIA
            date: YYYY-MM-DD
        """
        return json.dumps(offers, indent=2)

    @tool
    def search_flights_lean(origin: str, destination: str, date: str) -> str:
        """Search flights between two cities on a date. Returns the 3 cheapest offers, key fields only.

        Args:
            origin: IATA code, e.g. JFK
            destination: IATA code, e.g. MIA
            date: YYYY-MM-DD
        """
        best = sorted(offers, key=lambda o: o["price_usd"])[:3]
        return json.dumps([{k: o[k] for k in _KEYS} for o in best])

    @tool
    def search_flights_cheapest(origin: str, destination: str, date: str) -> str:
        """Search flights between two cities on a date. Returns ONLY the single cheapest offer, key fields only.

        Args:
            origin: IATA code, e.g. JFK
            destination: IATA code, e.g. MIA
            date: YYYY-MM-DD
        """
        best = min(offers, key=lambda o: o["price_usd"])
        return json.dumps([{k: best[k] for k in _KEYS}])

    return {"naive": search_flights_naive, "lean": search_flights_lean, "cheapest": search_flights_cheapest}
