"""Solution, module 05 exercise: where does trimming the tool result start to hurt?

`cheapest` returns one offer, `lean` returns three. Both pick the offers in Python, so for the question
"which is the cheapest" they are enough and `cheapest` is smaller. Ask a different question, "of the three cheapest
offers, which has the fewest stops", and `cheapest` has already thrown away the data the answer needs.
This check is offline: it reads the tool output and asks whether the answer is still in it. No model is involved.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "modules" / "05-observability-and-cost"))

from local_tools import _offers, search_flights_cheapest, search_flights_lean  # noqa: E402


def fewest_stops_of_three_cheapest(route) -> str:
    three = sorted(_offers(*route), key=lambda o: o["price_usd"])[:3]
    return min(three, key=lambda o: (o["stops"], o["price_usd"]))["offer_id"]


def answerable(tool_fn, route) -> bool:
    """True if the offer id that answers the fewest-stops question is inside the tool output."""
    offers = json.loads(tool_fn(*route))
    return fewest_stops_of_three_cheapest(route) in {o["offer_id"] for o in offers}


def routes_where_trimming_hurts(dates=("2030-01-15", "2030-02-20", "2030-03-05", "2030-04-10", "2030-05-01")):
    """Routes (seeded) where `lean` can answer the fewest-stops question and `cheapest` cannot."""
    out = []
    for d in dates:
        for o, dst in (("JFK", "MIA"), ("JFK", "LAX"), ("ORD", "SEA")):
            r = (o, dst, d)
            if answerable(search_flights_lean, r) and not answerable(search_flights_cheapest, r):
                out.append(r)
    return out


if __name__ == "__main__":
    hurt = routes_where_trimming_hurts()
    print(f"{len(hurt)} of 15 seeded routes: lean can answer, cheapest cannot. First: {hurt[:1]}")
