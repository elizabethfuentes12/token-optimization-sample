"""Deterministic travel tools for the capstone module. No API keys, no network.

The same two tools exist in a NAIVE form (return everything) and a LEAN form (return only what the
agent needs to decide). The data is generated from a fixed seed so every attendee sees the same payload.

Inspired by the travel agent in elizabethfuentes12/observability-for-agents-sample-for-aws
(01-agent-metrics), which used the Duffel sandbox API. This version is local so the tutorial works
with poor conference Wi-Fi and without third-party signups.
"""

import json
import random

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


def cheapest_offer_id(origin: str, destination: str, date: str) -> str:
    """Ground truth for the check: the offer id the agent should pick."""
    return min(_offers(origin, destination, date), key=lambda o: o["price_usd"])["offer_id"]
