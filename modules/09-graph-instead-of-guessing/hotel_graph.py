"""Module 09: the hotel facts as a property graph in Relate (embedded, in process), plus the three ways to read it.

    world = generate_world(seed)                    # token_lab.m09_helpers (stdlib)
    store = HotelStore(world)                       # builds the graph and the chunk vectors, then reopens read-only
    store.vector_search("hotels with a spa", k=5)   # variant 1 and 2: cosine over chunk embeddings, in Cypher
    store.graph_query("count", city="Oslo", amenity="spa", min_rating=4.0)   # variant 3: harness-written templates
    store.run_cypher("MATCH (h:Hotel) RETURN count(h) AS n")                  # variant 4: model-written, read-only

Relate API facts used here (relate-db 1.6.0, checked against the installed package, not only the docs):
``relate.connect(path, read_only=True)``, ``db.execute(cypher, params)`` returns a Cursor whose ``fetchall()`` gives
``Record`` dicts, ``db.classify(cypher)`` returns the plan-derived ``query_type`` ('r', 'w', 'rw', 's') WITHOUT running
the statement, and ``vector.similarity.cosine(a, b)`` returns (1 + cosine) / 2, which ranks like cosine.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import relate

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from token_lab.embeddings import HashingEmbedder  # noqa: E402
from token_lab.m09_helpers import AMENITIES, CITIES, ROOM_TYPES, World, chunk_text  # noqa: E402

SCHEMA = """Graph schema (property names are exact):
  (Hotel {id, name, rating, rooms})            rating is the guest rating 0 to 5
  (City {name, country})                       (Hotel)-[:LOCATED_IN]->(City)
  (Amenity {name})                             (Hotel)-[:OFFERS]->(Amenity)
  (Room {type, rate})                          (Hotel)-[:HAS_ROOM]->(Room); type is 'Standard', 'Deluxe' or 'Suite'; rate is USD per night
Amenity names: """ + ", ".join(sorted(AMENITIES))

AGGREGATES = ("count", "list", "cheapest_standard", "avg_standard_rate", "cities_without", "facts")
MAX_ROWS = 25


class GraphToolError(ValueError):
    """A bad argument. The message is returned to the model so it can retry; it never reaches the database."""


class HotelStore:
    """One seed's hotel graph. Built once, then reopened READ-ONLY, so no tool can change the data.

    Relate connections are thread-affine (DB-API threadsafety 1: "used from a thread other than the one that opened it"
    is an error), and Strands runs sync tools on worker threads. So every database call of this store runs on ONE
    dedicated thread that opened the connection; callers on any thread just wait for the result.
    """

    def __init__(self, world: World, embedder=None, read_only: bool = True):
        self.world = world
        self.embedder = embedder or HashingEmbedder()
        self._tmp = tempfile.mkdtemp(prefix="m09-graph-")
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="relate")
        self._on_thread(self._open, read_only)
        self.cities = {c.lower(): c for c in sorted({h.city for h in world.hotels})}
        self.amenities = {a.lower(): a for a in AMENITIES}
        self.hotel_names = {h.name.lower(): h.name for h in world.hotels}

    def _on_thread(self, fn, *args):
        return self._pool.submit(fn, *args).result()

    def _open(self, read_only: bool) -> None:
        path = str(Path(self._tmp) / "hotels.relate")
        w = relate.connect(path)
        self._build(w)
        w.close()                                              # file-backed databases persist on close
        self.db = relate.connect(path, read_only=read_only)

    # ------------------------------------------------------------------ build
    def _build(self, db) -> None:
        for city in sorted({h.city for h in self.world.hotels}):
            db.execute("CREATE (:City {name: $name, country: $country})", {"name": city, "country": CITIES[city]})
        for a in AMENITIES:
            db.execute("CREATE (:Amenity {name: $name})", {"name": a})
        for h in self.world.hotels:
            db.execute("MATCH (c:City {name: $city}) CREATE (:Hotel {id: $id, name: $name, rating: $rating, rooms: $rooms})-[:LOCATED_IN]->(c)",
                       {"city": h.city, "id": h.hid, "name": h.name, "rating": h.rating, "rooms": h.rooms})
            for t in ROOM_TYPES:
                db.execute("MATCH (h:Hotel {id: $id}) CREATE (h)-[:HAS_ROOM]->(:Room {type: $type, rate: $rate})",
                           {"id": h.hid, "type": t, "rate": h.rates[t]})
            for a in h.amenities:
                db.execute("MATCH (h:Hotel {id: $id}), (a:Amenity {name: $a}) CREATE (h)-[:OFFERS]->(a)", {"id": h.hid, "a": a})
            # the same facts as text, embedded: the vector layer lives in the SAME database as the graph
            text = chunk_text(h)
            db.execute("MATCH (h:Hotel {id: $id}) CREATE (:Chunk {hotel_id: $id, text: $text, embedding: $emb})-[:ABOUT]->(h)",
                       {"id": h.hid, "text": text, "emb": self.embedder.embed(text)})

    def close(self) -> None:
        try:
            self._on_thread(self.db.close)
        finally:
            self._pool.shutdown()
            shutil.rmtree(self._tmp, ignore_errors=True)

    # ------------------------------------------------------------------ variant 1 and 2: vector RAG
    def vector_search(self, query: str, k: int = 5) -> list[dict]:
        return self._on_thread(self._vector_search, query, k)

    def _vector_search(self, query: str, k: int) -> list[dict]:
        """Top-k chunks by cosine of HashingEmbedder vectors, ranked inside Relate (ties broken by hotel id)."""
        rows = self.db.execute(
            "MATCH (c:Chunk) RETURN c.hotel_id AS hotel_id, c.text AS text, vector.similarity.cosine(c.embedding, $q) AS score "
            "ORDER BY score DESC, hotel_id LIMIT $k", {"q": self.embedder.embed(query), "k": int(k)}).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ variant 3: harness-written templates
    def _norm(self, value, table: dict, label: str):
        if value is None:
            return None
        got = table.get(str(value).strip().lower())
        if got is None:
            raise GraphToolError(f"unknown {label} {value!r}. Valid {label} values: {', '.join(sorted(table.values()))}")
        return got

    def graph_query(self, aggregate: str, city: str | None = None, amenity: str | None = None,
                    min_rating: float | None = None, hotel: str | None = None) -> dict:
        return self._on_thread(self._graph_query, aggregate, city, amenity, min_rating, hotel)

    def _graph_query(self, aggregate: str, city, amenity, min_rating, hotel) -> dict:
        """Run one parameterized template. Model text only ever becomes a bound PARAMETER, never Cypher text.

        Raises GraphToolError for unknown aggregates, cities, amenities or hotels, with the valid values in the message.
        """
        if aggregate not in AGGREGATES:
            raise GraphToolError(f"unknown aggregate {aggregate!r}. Valid aggregates: {', '.join(AGGREGATES)}")
        city = self._norm(city, self.cities, "city")
        amenity = self._norm(amenity, self.amenities, "amenity")
        if min_rating is not None:
            min_rating = float(min_rating)
        params: dict = {}
        conds = []
        if city is not None:
            conds.append("c.name = $city")
            params["city"] = city
        if amenity is not None and aggregate != "cities_without":
            conds.append("EXISTS { MATCH (h)-[:OFFERS]->(:Amenity {name: $amenity}) }")
            params["amenity"] = amenity
        if min_rating is not None:
            conds.append("h.rating >= $min_rating")
            params["min_rating"] = min_rating
        where = (" WHERE " + " AND ".join(conds)) if conds else ""
        base = "MATCH (h:Hotel)-[:LOCATED_IN]->(c:City)"
        if aggregate == "count":
            rows = self._run(f"{base}{where} RETURN count(h) AS count", params)
            return {"count": rows[0]["count"]}
        if aggregate == "list":
            rows = self._run(f"{base}{where} RETURN h.name AS hotel, h.rating AS rating, c.name AS city ORDER BY c.name, h.name", params)
            return {"hotels": rows, "note": None if rows else "no hotel matches"}
        if aggregate in ("cheapest_standard", "avg_standard_rate"):
            m = f"{base} MATCH (h)-[:HAS_ROOM]->(r:Room {{type: 'Standard'}}){where}"
            if aggregate == "cheapest_standard":
                rows = self._run(f"{m} RETURN h.name AS hotel, c.name AS city, r.rate AS standard_rate ORDER BY r.rate, h.name LIMIT 1", params)
                return rows[0] if rows else {"hotel": None, "note": "no hotel matches"}
            rows = self._run(f"{m} RETURN avg(r.rate) AS avg, count(h) AS hotels", params)
            r = rows[0]
            return {"avg_standard_rate": None, "hotels": 0, "note": "no hotel matches"} if not r["hotels"] else \
                {"avg_standard_rate": round(float(r["avg"]), 2), "hotels": r["hotels"]}
        if aggregate == "cities_without":
            if amenity is None:
                raise GraphToolError("cities_without needs an amenity")
            rows = self._run("MATCH (c:City) WHERE NOT EXISTS { MATCH (c)<-[:LOCATED_IN]-(:Hotel)-[:OFFERS]->(:Amenity {name: $amenity}) } "
                             "RETURN c.name AS city ORDER BY city", {"amenity": amenity})
            return {"cities": [r["city"] for r in rows], "note": None if rows else "every city has at least one such hotel"}
        # facts
        name = self._norm(hotel, self.hotel_names, "hotel")
        if name is None:
            raise GraphToolError("facts needs a hotel name")
        p = {"name": name}
        h = self._run("MATCH (h:Hotel {name: $name})-[:LOCATED_IN]->(c:City) RETURN h.name AS hotel, c.name AS city, h.rating AS rating, h.rooms AS rooms", p)[0]
        rates = self._run("MATCH (:Hotel {name: $name})-[:HAS_ROOM]->(r:Room) RETURN r.type AS type, r.rate AS rate", p)
        am = self._run("MATCH (:Hotel {name: $name})-[:OFFERS]->(a:Amenity) RETURN a.name AS name ORDER BY name", p)
        return {**h, "rates": {r["type"]: r["rate"] for r in rates}, "amenities": [a["name"] for a in am]}

    def _run(self, cypher: str, params: dict) -> list[dict]:
        return [dict(r) for r in self.db.execute(cypher, params).fetchall()]

    # ------------------------------------------------------------------ variant 4: model-written Cypher, read-only
    def run_cypher(self, query: str) -> dict:
        return self._on_thread(self._run_cypher, query)

    def _run_cypher(self, query: str) -> dict:
        """Run ONE model-written Cypher statement. Two guards: ``classify`` must say read-only ('r') BEFORE it runs,
        and the connection itself is read-only. At most MAX_ROWS rows come back, and the timeout is 5 s.
        Errors are returned as text so the model can fix its query."""
        q = (query or "").strip().rstrip(";")
        if not q:
            return {"error": "empty query"}
        try:
            kind = self.db.classify(q).query_type
            if kind != "r":
                return {"error": f"only read-only queries are allowed (this one is type {kind!r})"}
            self.db.statement_timeout = 5
            rows = [dict(r) for r in self.db.execute(q).fetchall()]
        except relate.Error as exc:
            return {"error": f"{type(exc).__name__}: {str(exc)[:300]}"}
        return {"rows": rows[:MAX_ROWS], "row_count": len(rows),
                "note": "no rows returned" if not rows else (f"showing the first {MAX_ROWS} rows" if len(rows) > MAX_ROWS else None)}


def as_text(obj) -> str:
    """Compact JSON for a tool result (what the model reads and what the evaluation counts)."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str)
