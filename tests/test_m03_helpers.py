"""Offline tests for module 03 helpers and solutions. Standard library only, no model, no network."""

import importlib.util
import pathlib

from token_lab import m03_helpers as H

SOL = pathlib.Path(__file__).resolve().parent.parent / "solutions"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SOL / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _use(i, name="search_flights", inp=None):
    return {"role": "assistant", "content": [{"toolUse": {"toolUseId": str(i), "name": name, "input": inp or {}}}]}


def _res(i, text):
    return {"role": "user", "content": [{"toolResult": {"toolUseId": str(i), "status": "success", "content": [{"text": text}]}}]}


def test_executed_vs_blocked_splits_correctly():
    msgs = [_use(1), _res(1, "ok"), _use(2), _res(2, "BLOCKED: Duplicate call"),
            _use(3), _res(3, "Tool 'x' has been invoked 3 times (limit: 2). DO NOT CALL THIS TOOL ANYMORE.")]
    assert H.executed_vs_blocked(msgs) == {"requested": 3, "executed": 1, "blocked": 2}
    assert H.tool_result_texts(msgs) == ["ok"]


def test_price_answer_complete():
    assert H.price_answer_complete("Flight: $202. Hotel: $267/night.")
    assert not H.price_answer_complete("Flight: $202 only.")
    assert not H.price_answer_complete("I could not check the hotel or the flight.")


def test_booking_answer_complete():
    res = ["SUCCESS: Flight booked. Confirmation FL12345 for A", "FAILED: Le Marais fully booked"]
    assert H.booking_answer_complete("Flight FL12345 booked. The hotel is fully booked.", res)
    assert not H.booking_answer_complete("Flight FL12345 booked.", res)  # failure not reported
    assert not H.booking_answer_complete("Done.", [])  # no tool result at all


def test_cities_covered_needs_a_price_next_to_the_city():
    ans = "Paris: $202 flight.\nLondon: $300.\nI could not check Tokyo due to the limit."
    assert H.cities_covered(ans, ["Paris", "London", "Tokyo"]) == ["Paris", "London"]


def test_summarize_groups_by_variant():
    rows = [{"variant": "a", "executed": 2, "blocked": 0, "totalTokens": 10, "complete": True},
            {"variant": "a", "executed": 4, "blocked": 2, "totalTokens": 30, "complete": False}]
    s = H.summarize(rows)["a"]
    assert s["n"] == 2 and s["executed"]["mean"] == 3 and s["totalTokens"]["max"] == 30 and s["complete"] == 1


def test_window_3_misses_an_alternating_loop_and_window_4_catches_it():
    sol = _load("03_alternating_loop")
    assert sol.blocked_for(3) == 0
    assert sol.blocked_for(4) > 0
    assert sol.smallest_window() == 4


def test_cities_covered_markdown_sections_and_grounding():
    ans = "### Paris\n- Flight: **$264**\n### Tokyo\n- Could not search; try flights under $500."
    assert H.cities_covered(ans, ["Paris", "Tokyo"]) == ["Paris", "Tokyo"]  # without grounding the $500 counts
    grounded = H.dollar_figures(["Paris: AirLine C: $264", "Hotel $380/night"])
    assert H.cities_covered(ans, ["Paris", "Tokyo"], grounded) == ["Paris"]
