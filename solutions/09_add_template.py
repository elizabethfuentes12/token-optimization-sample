"""Solution, module 09 exercise: add a NEW template to the graph tool and check it against Python ground truth.

Question to support: "Which city has the most hotels with <amenity>?" (ties return every city). A vector search cannot
answer it without reading every hotel; a template answers it in one query and the model only passes parameters.

Steps the exercise asks for:
1. Write the Cypher, with the amenity as a PARAMETER (never format model text into the query).
2. Compute the same answer in Python from the generated facts.
3. Check that they agree on many seeds, with no model involved.

Run:  python solutions/09_add_template.py   (needs relate-db)
"""

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "modules" / "09-graph-instead-of-guessing"))

from hotel_graph import HotelStore  # noqa: E402
from token_lab.m09_helpers import AMENITIES, generate_world  # noqa: E402

BUSIEST_CITY = (
    "MATCH (h:Hotel)-[:LOCATED_IN]->(c:City), (h)-[:OFFERS]->(:Amenity {name: $amenity}) "
    "WITH c.name AS city, count(h) AS n "
    "WITH max(n) AS top, collect({city: city, n: n}) AS rows "
    "UNWIND rows AS r WITH r, top WHERE r.n = top RETURN r.city AS city, r.n AS hotels ORDER BY city"
)


def busiest_city(store: HotelStore, amenity: str) -> dict:
    """The template as the tool would run it: ``amenity`` is bound, the Cypher text is fixed."""
    rows = store._on_thread(lambda: [dict(r) for r in store.db.execute(BUSIEST_CITY, {"amenity": amenity}).fetchall()])
    return {"cities": [r["city"] for r in rows], "hotels": rows[0]["hotels"] if rows else 0}


def busiest_city_truth(world, amenity: str) -> dict:
    """Ground truth in Python, from the generated facts."""
    per_city = Counter(h.city for h in world.hotels if amenity in h.amenities)
    if not per_city:
        return {"cities": [], "hotels": 0}
    top = max(per_city.values())
    return {"cities": sorted(c for c, n in per_city.items() if n == top), "hotels": top}


def check(seeds=range(1, 13)) -> tuple[int, int]:
    """(agreements, checks) over every seed and amenity."""
    ok = n = 0
    for s in seeds:
        world = generate_world(s)
        store = HotelStore(world)
        try:
            for a in AMENITIES:
                n += 1
                ok += busiest_city(store, a) == busiest_city_truth(world, a)
        finally:
            store.close()
    return ok, n


if __name__ == "__main__":
    ok, n = check()
    print(f"template agrees with Python ground truth on {ok} of {n} (seed, amenity) checks")
