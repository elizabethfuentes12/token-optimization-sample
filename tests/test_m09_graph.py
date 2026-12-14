"""Module 09 offline tests: the Relate graph, the templates against Python ground truth, the read-only guards,
the vector layer and the exercise solution. No model, no network. Skipped when relate-db is not installed."""

import importlib.util
import sys
from pathlib import Path

import pytest

relate = pytest.importorskip("relate")
ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "modules" / "09-graph-instead-of-guessing"
sys.path.insert(0, str(MOD))

# Loaded under a unique name, like the module 08 tests: other modules have files with the same names.
_spec = importlib.util.spec_from_file_location("m09_hotel_graph", MOD / "hotel_graph.py")
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)

from token_lab import cosine, m09_helpers as M  # noqa: E402

SEEDS = (1, 2, 3, 4, 5, 6)


@pytest.fixture(scope="module")
def stores():
    made = {s: G.HotelStore(M.generate_world(s)) for s in SEEDS}
    yield made
    for st in made.values():
        st.close()


def test_the_graph_has_every_fact_of_the_world(stores):
    for s, st in stores.items():
        w = st.world
        n = lambda q: st._on_thread(lambda: st.db.execute(q).fetchall()[0]["n"])  # noqa: E731
        assert n("MATCH (h:Hotel) RETURN count(h) AS n") == len(w.hotels)
        assert n("MATCH (:Hotel)-[:HAS_ROOM]->(r:Room) RETURN count(r) AS n") == 3 * len(w.hotels)
        assert n("MATCH (:Hotel)-[:OFFERS]->(:Amenity) RETURN count(*) AS n") == sum(len(h.amenities) for h in w.hotels)
        assert n("MATCH (c:Chunk) RETURN count(c) AS n") == len(w.hotels)


@pytest.mark.parametrize("seed", SEEDS)
def test_templates_match_the_python_ground_truth(stores, seed):
    st = stores[seed]
    for q in M.make_questions(seed, st.world):
        k, t = q["kind"], q["truth"]
        if k == "lookup":
            r = st.graph_query("facts", hotel=q["hotel"])
            assert (r["rating"], r["rates"]["Standard"]) == (t["rating"], t["rate"])
        elif k == "count_filter":
            assert st.graph_query("count", q["city"], q["amenity"], q["min_rating"]) == {"count": t["count"]}
        elif k == "cheapest":
            r = st.graph_query("cheapest_standard", q["city"], q["amenity"])
            assert (r["hotel"], r["standard_rate"]) == (t["hotel"], t["rate"])
        elif k == "avg_rate":
            assert st.graph_query("avg_standard_rate", q["city"], q["amenity"])["avg_standard_rate"] == t["avg"]
        elif k == "none_match":
            r = st.graph_query("list", q["city"], q["amenity"])           # honest empty: an empty list, never invented rows
            assert r["hotels"] == [] and r["note"] == "no hotel matches"
        elif k == "cities_without":
            assert st.graph_query("cities_without", amenity=q["amenity"])["cities"] == t["cities"]


def test_arguments_are_normalised_and_bad_ones_list_the_valid_values(stores):
    st = stores[1]
    city = next(iter(st.cities.values()))
    assert st.graph_query("count", city.upper(), "SPA") == st.graph_query("count", city, "spa")
    with pytest.raises(G.GraphToolError, match="Valid city values"):
        st.graph_query("count", city="Atlantis")
    with pytest.raises(G.GraphToolError, match="Valid amenity values"):
        st.graph_query("count", amenity="helipad")
    with pytest.raises(G.GraphToolError, match="Valid aggregates"):
        st.graph_query("drop_everything")


def test_model_text_is_only_ever_a_parameter(stores):
    """An injection attempt in a parameter is just an unknown city: it never reaches the Cypher text."""
    st = stores[1]
    with pytest.raises(G.GraphToolError):
        st.graph_query("count", city="Oslo' DETACH DELETE h //")
    assert st.graph_query("count")["count"] == len(st.world.hotels)


def test_run_cypher_allows_reads_and_refuses_writes(stores):
    st = stores[1]
    ok = st.run_cypher("MATCH (h:Hotel) RETURN count(h) AS n")
    assert ok["rows"] == [{"n": len(st.world.hotels)}]
    for bad in ("MATCH (h:Hotel) DETACH DELETE h", "CREATE (:Hotel {name: 'x'})", "MATCH (h:Hotel) SET h.rating = 0 RETURN h"):
        assert "only read-only" in st.run_cypher(bad)["error"]
    assert st.run_cypher("MATCH (h:Hotel) RETURN count(h) AS n")["rows"] == [{"n": len(st.world.hotels)}]   # nothing changed
    assert "error" in st.run_cypher("MATCH (h:Hotel RETURN h")
    assert st.run_cypher("MATCH (h:Hotel) WHERE h.rating > 9 RETURN h.name")["note"] == "no rows returned"
    assert st.run_cypher("")["error"] == "empty query"


def test_the_connection_itself_is_read_only_even_without_the_classify_guard(stores):
    st = stores[1]
    with pytest.raises(relate.Error):
        st._on_thread(lambda: st.db.execute("CREATE (:Hotel {name: 'x'})"))


def test_row_cap(stores):
    st = stores[1]
    r = st.run_cypher("MATCH (h:Hotel) RETURN h.name AS name")
    assert len(r["rows"]) == G.MAX_ROWS and r["row_count"] == len(st.world.hotels) and "first 25" in r["note"]


def test_vector_search_inside_relate_ranks_like_python_cosine(stores):
    st = stores[1]
    w = st.world
    query = "hotels in Oslo with a spa"
    got = [h["hotel_id"] for h in st.vector_search(query, 5)]
    qv = st.embedder.embed(query)
    want = [hid for _, hid in sorted(((-cosine(qv, st.embedder.embed(M.chunk_text(h))), h.hid) for h in w.hotels))[:5]]
    assert got == want
    assert len(st.vector_search(query, 20)) == 20


def test_top_k_cannot_cover_a_city_the_graph_covers(stores):
    """The mechanism of the module: 5 chunks cannot hold every hotel of a city with 6 to 9 hotels."""
    st = stores[1]
    city_ids = {h.hid for h in st.world.hotels if h.city == "Seattle"}
    assert len(city_ids) >= 6
    hits = {h["hotel_id"] for h in st.vector_search("hotels in Seattle", 5)}
    assert not city_ids <= hits
    assert st.graph_query("count", city="Seattle")["count"] == len(city_ids)


def test_exercise_solution_agrees_with_python():
    spec = importlib.util.spec_from_file_location("sol09", ROOT / "solutions" / "09_add_template.py")
    sol = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sol)
    ok, n = sol.check(seeds=range(1, 4))
    assert ok == n == 3 * len(M.AMENITIES)


def test_tools_enforce_the_call_cap_and_report_errors_and_coverage():
    pytest.importorskip("strands")
    spec = importlib.util.spec_from_file_location("m09_hotel_tools", MOD / "hotel_tools.py")
    T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T)
    import hotel_graph as HG                              # hotel_tools imports this module, so the store must come from it too
    st = HG.HotelStore(M.generate_world(2))
    try:
        (vec,), trace = T.make_trial_tools(st, "vector")
        out = vec("hotels in Oslo")                       # a Strands tool is still callable as a plain function
        assert out.count("---") == 4 and len(trace["retrieved"]) == 5
        for _ in range(T.MAX_TOOL_CALLS + 1):
            last = vec("anything")
        assert last == T.OVER_BUDGET and trace["capped"] == 2 and trace["calls"] == T.MAX_TOOL_CALLS + 2
        (g,), gtrace = T.make_trial_tools(st, "graph")
        assert '"error"' in g(aggregate="count", city="Atlantis") and gtrace["errors"] == 1
        assert g(aggregate="count") == '{"count":%d}' % len(st.world.hotels)
        (c,), ctrace = T.make_trial_tools(st, "graph_cypher")
        assert "only read-only" in c(query="MATCH (h:Hotel) DELETE h") and ctrace["errors"] == 1
        needed = [h.hid for h in st.world.hotels]
        assert 0.0 <= T.coverage(trace, needed) <= 1.0
    finally:
        st.close()
