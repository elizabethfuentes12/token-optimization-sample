"""Module 05 offline tests: the seeded tools and the id-AND-price answer check (no model, no network)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("strands")
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "modules" / "05-observability-and-cost"))

from local_tools import (VARIANTS, cheapest_offer, check_answer, search_flights_cheapest,  # noqa: E402
                         search_flights_lean, search_flights_naive)
from token_lab import count_tokens  # noqa: E402

ROUTE = ("JFK", "MIA", "2030-01-15")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "solutions" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_tools_are_deterministic_and_pick_the_offers_in_python():
    truth = cheapest_offer(*ROUTE)
    lean = json.loads(search_flights_lean(*ROUTE))
    one = json.loads(search_flights_cheapest(*ROUTE))
    assert len(json.loads(search_flights_naive(*ROUTE))) == 12 and len(lean) == 3 and len(one) == 1
    assert lean[0]["offer_id"] == one[0]["offer_id"] == truth["offer_id"]
    assert [o["price_usd"] for o in lean] == sorted(o["price_usd"] for o in lean)
    assert search_flights_cheapest(*ROUTE) == search_flights_cheapest(*ROUTE)


def test_tool_output_shrinks_naive_lean_cheapest():
    sizes = [count_tokens(VARIANTS[v](*ROUTE)) for v in ("naive", "lean", "cheapest")]
    assert sizes[0] > sizes[1] > sizes[2]


def test_check_answer_needs_the_id_and_the_price():
    t = cheapest_offer(*ROUTE)
    ok = check_answer(f"The cheapest is {t['offer_id']} at ${t['price_usd']:.2f}.", ROUTE)
    assert ok == {"id_ok": True, "price_ok": True, "correct": True}
    wrong_price = check_answer(f"The cheapest is {t['offer_id']} at $199.99.", ROUTE)
    assert wrong_price["id_ok"] and not wrong_price["price_ok"] and not wrong_price["correct"]
    wrong_id = check_answer(f"off_000_00000000 costs {t['price_usd']}", ROUTE)
    assert not wrong_id["id_ok"] and wrong_id["price_ok"] and not wrong_id["correct"]
    assert check_answer(f"{t['offer_id']} for {t['price_usd']:,.2f} dollars", ROUTE)["correct"]


def test_break_even_solution_finds_routes_where_trimming_hurts():
    sol = _load("05_break_even")
    hurt = sol.routes_where_trimming_hurts()
    assert hurt, "expected at least one seeded route where `cheapest` cannot answer the fewest-stops question"
    for r in hurt:
        assert sol.answerable(search_flights_lean, r) and not sol.answerable(search_flights_cheapest, r)


def test_spread_report_solution():
    sol = _load("06_spread_report")
    rows = [{"variant": "naive", "totalTokens": t} for t in (3959, 3967)] + [{"variant": "lean", "totalTokens": t} for t in (580, 586)]
    sp = sol.spread(rows)
    assert sol.cheaper_beyond_spread(sp, "lean", "naive") and not sol.cheaper_beyond_spread(sp, "naive", "lean")
    overlap = sol.spread([{"variant": "a", "totalTokens": 100}, {"variant": "a", "totalTokens": 120},
                          {"variant": "b", "totalTokens": 110}, {"variant": "b", "totalTokens": 130}])
    assert not sol.cheaper_beyond_spread(overlap, "a", "b")
