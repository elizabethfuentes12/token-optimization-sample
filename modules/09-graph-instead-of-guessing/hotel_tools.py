"""Module 09: the four tool sets the agent can be given. Same agent, same questions, same data; only the tools differ.

    vector       search_hotel_faqs      top-5 text chunks by embedding similarity; the MODEL counts and compares
    vector_k20   search_hotel_faqs      the same tool with k = 20 (the 'just retrieve more' control)
    graph        hotel_query            harness-written Cypher templates; model text only becomes parameters
    graph_cypher run_cypher             the model writes the Cypher; the harness only checks it is read-only

``make_trial_tools(store, variant)`` returns ``(tools, trace)``: the Strands tools bound to one seed's store and a trace
the evaluation reads (tool calls, tool errors, which hotels the vector search returned).
"""

from __future__ import annotations

from hotel_graph import AGGREGATES, SCHEMA, GraphToolError, HotelStore, as_text
from strands import tool

VARIANTS = ("vector", "vector_k20", "graph", "graph_cypher")
K = {"vector": 5, "vector_k20": 20}
MAX_TOOL_CALLS = 6      # harness rule, the same for every variant: a loop of searches is cut off, not paid for
OVER_BUDGET = ("Tool call limit reached for this question. Do not call tools again: "
               "answer from what you have already seen, or say NONE if it does not show the answer.")
SYSTEM = ("You are a hotel information assistant. Answer using only what the tools return. "
          "If the tools show that nothing matches, say NONE instead of guessing. "
          "End with the single ANSWER line in the format the user asks for.")


def make_trial_tools(store: HotelStore, variant: str):
    trace = {"calls": 0, "errors": 0, "capped": 0, "retrieved": set()}

    def over_budget() -> bool:
        """Count a call; True when it is past the cap (the tool then returns OVER_BUDGET without touching the store)."""
        trace["calls"] += 1
        if trace["calls"] > MAX_TOOL_CALLS:
            trace["capped"] += 1
            return True
        return False

    if variant in K:
        k = K[variant]

        def search_hotel_faqs(query: str) -> str:
            if over_budget():
                return OVER_BUDGET
            hits = store.vector_search(query, k)
            trace["retrieved"].update(h["hotel_id"] for h in hits)
            return "\n---\n".join(h["text"] for h in hits)

        search_hotel_faqs.__doc__ = f"""Search the hotel FAQ documents by similarity (standard RAG).

        Returns the {k} passages most similar to the query, one passage per hotel. Similarity search returns the
        closest passages even when they do not contain the answer, and it does not return every hotel.

        Args:
            query: What to look for, in natural language, e.g. 'hotels in Oslo with a spa'.
        """
        return [tool(search_hotel_faqs)], trace

    if variant == "graph":
        def hotel_query(aggregate: str, city: str | None = None, amenity: str | None = None,
                        min_rating: float | None = None, hotel: str | None = None) -> str:
            if over_budget():
                return OVER_BUDGET
            try:
                return as_text(store.graph_query(aggregate, city, amenity, min_rating, hotel))
            except GraphToolError as exc:
                trace["errors"] += 1
                return as_text({"error": str(exc)})

        hotel_query.__doc__ = f"""Ask the hotel knowledge graph. The database computes the answer over ALL hotels.

        Args:
            aggregate: One of {', '.join(AGGREGATES)}.
                count: number of hotels matching the filters.
                list: the matching hotels with their guest rating.
                cheapest_standard: the matching hotel with the lowest Standard room rate, and that rate.
                avg_standard_rate: average Standard room rate over the matching hotels.
                cities_without: cities that have no hotel with the given amenity (needs amenity).
                facts: rating, rooms, rates and amenities of one hotel (needs hotel).
            city: Only hotels in this city.
            amenity: Only hotels with this amenity, e.g. 'spa' or 'swimming pool'.
            min_rating: Only hotels with a guest rating at or above this number.
            hotel: Hotel name, for facts.
        """
        return [tool(hotel_query)], trace

    if variant == "graph_cypher":
        def run_cypher(query: str) -> str:
            if over_budget():
                return OVER_BUDGET
            out = store.run_cypher(query)
            if "error" in out:
                trace["errors"] += 1
            return as_text(out)

        run_cypher.__doc__ = f"""Run ONE read-only Cypher query against the hotel knowledge graph and return the rows.

        {SCHEMA}

        Use count(), avg(), min() and WHERE in the query so the database computes the answer. Write queries are refused.
        Errors are returned as text so you can fix the query.

        Args:
            query: A single read-only Cypher statement.
        """
        return [tool(run_cypher)], trace

    raise ValueError(f"unknown variant {variant!r}")


def coverage(trace: dict, needed: list[str]) -> float | None:
    """Share of the hotels the answer depends on that the vector search ever returned. Only meaningful for the
    vector variants (the graph variants never retrieve chunks)."""
    return len(set(needed) & trace["retrieved"]) / len(needed) if needed else None
