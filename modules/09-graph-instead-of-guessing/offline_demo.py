"""Module 09 offline demo: no model, no key, no network. Needs `pip install relate-db` (about 30 MB, no other dependencies).

    python offline_demo.py [seed]

For one seed it asks the six questions three ways and prints, next to the Python ground truth:
* what the vector tool would hand the model (top-5 chunks): how many of the hotels the answer depends on are in them;
* what the graph tool returns for the same question (one small JSON object, computed over every hotel).
Token counts here are ESTIMATES (token_lab.count_tokens), not provider usage.
"""

import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "src"))

from hotel_graph import HotelStore, as_text  # noqa: E402
from token_lab import count_tokens  # noqa: E402
from token_lab import m09_helpers as M  # noqa: E402


def graph_answer(store: HotelStore, q: dict) -> dict:
    k = q["kind"]
    if k == "lookup":
        return store.graph_query("facts", hotel=q["hotel"])
    if k == "count_filter":
        return store.graph_query("count", q["city"], q["amenity"], q["min_rating"])
    if k == "cheapest":
        return store.graph_query("cheapest_standard", q["city"], q["amenity"])
    if k == "avg_rate":
        return store.graph_query("avg_standard_rate", q["city"], q["amenity"])
    if k == "none_match":
        return store.graph_query("list", q["city"], q["amenity"])
    return store.graph_query("cities_without", amenity=q["amenity"])


def main(seed: int = 1) -> None:
    world = M.generate_world(seed)
    store = HotelStore(world)
    print(f"seed {seed}: {len(world.hotels)} hotels in {len({h.city for h in world.hotels})} cities; graph and chunk vectors live in one Relate database\n")
    try:
        for q in M.make_questions(seed, world):
            hits = store.vector_search(q["question"], 5)
            got = {h["hotel_id"] for h in hits}
            cov = len(got & set(q["needed"])) / len(q["needed"])
            vec_tokens = count_tokens("\n---\n".join(h["text"] for h in hits))
            g = as_text(graph_answer(store, q))
            print(f"[{q['kind']}] {q['question'].split(' Finish')[0]}")
            print(f"  truth (Python)   : {q['truth']}")
            print(f"  vector top-5     : {cov:.0%} of the {len(q['needed'])} hotels the answer depends on are in the chunks (~{vec_tokens} tokens)")
            print(f"  graph template   : {g[:150]}  (~{count_tokens(g)} tokens)\n")
    finally:
        store.close()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
