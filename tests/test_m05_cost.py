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


# ---- seeded family and grader (module 05/06 evaluation). The answers are REAL answers from
# docs/validation-results/module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json (gpt-4o-mini, temperature 0).
from local_tools import QUERY_KINDS, grade_cheapest, make_trial_tools, trial_spec  # noqa: E402

REAL_NAIVE_WRONG = 'The cheapest flight from MEX to LHR on 2030-12-04 is offer_id "off_002_18282577" with a price of 113.28 USD.\n'
REAL_LEAN_RIGHT = 'The cheapest flight from MEX to LHR on 2030-12-04 has an offer_id of "off_004_46090207" and costs 113.27 USD.\n'
REAL_TIE_RIGHT = 'The cheapest flight from SEA to MEX on 2030-08-07 has an offer_id of "off_004_35275663" and costs $233.97 USD.\n'


def test_trial_family_is_deterministic_and_covers_hard_cases():
    assert trial_spec(1, 1)["offers"] == trial_spec(1, 1)["offers"] and trial_spec(1, 1)["route"] != trial_spec(2, 1)["route"]
    kinds = {trial_spec(s, q)["kind"] for s in range(1, 13) for q in range(3)}
    assert kinds == {"standard", "near_tie", "tie", "trap"} and QUERY_KINDS[1] == "near_tie"
    sizes = {trial_spec(s, 0)["n_offers"] for s in range(1, 13)}
    assert len(sizes) > 4 and min(sizes) >= 6 and max(sizes) <= 24
    near = trial_spec(1, 1)
    p = sorted(o["price_usd"] for o in near["offers"])
    assert 0 < p[1] - p[0] <= 0.5
    tie = trial_spec(2, 2)
    assert tie["kind"] == "tie" and len(tie["acceptable_ids"]) == 2
    trap = trial_spec(1, 2)
    assert trap["kind"] == "trap" and all("price_eur" in o for o in trap["offers"])


def test_grader_known_wrong_real_answer_is_off_by_one_cent():
    g = grade_cheapest(REAL_NAIVE_WRONG, trial_spec(1, 1))
    assert not g["id_ok"] and not g["price_ok"] and not g["correct"]


def test_grader_known_correct_real_answers_and_tie():
    assert grade_cheapest(REAL_LEAN_RIGHT, trial_spec(1, 1))["correct"]
    assert grade_cheapest(REAL_TIE_RIGHT, trial_spec(2, 2))["correct"]            # either tied id is accepted
    assert not grade_cheapest(REAL_LEAN_RIGHT, trial_spec(2, 2))["correct"]       # a real answer for another trial is wrong here


def test_grader_rejects_a_list_of_every_offer_and_a_right_id_with_a_wrong_price():
    spec = trial_spec(1, 1)
    every = " ".join(o["offer_id"] for o in spec["offers"]) + f" {spec['min_price']}"
    assert not grade_cheapest(every, spec)["correct"]
    assert not grade_cheapest(f"{spec['acceptable_ids'][0]} costs 1.00", spec)["correct"]


def test_trial_tools_have_the_same_shapes_as_the_originals():
    spec = trial_spec(3, 0)
    tools = make_trial_tools(spec["offers"])
    out = {k: json.loads(t(*spec["route"])) for k, t in tools.items()}
    assert len(out["naive"]) == spec["n_offers"] and len(out["lean"]) == min(3, spec["n_offers"]) and len(out["cheapest"]) == 1
    assert out["lean"][0]["offer_id"] == out["cheapest"][0]["offer_id"] in spec["acceptable_ids"]
    assert set(out["cheapest"][0]) == {"offer_id", "airline", "price_usd", "departure", "duration_min", "stops"}


def test_spread_report_consistency_mode_and_sum_ratio():
    sol = _load("06_spread_report")
    rows = []
    for s in (1, 2):
        for rep in range(1, 6):
            rows.append({"variant": "naive", "seed": s, "size": 1, "rep": rep, "correct": s == 1 or rep < 3, "totalTokens": 1000})
            rows.append({"variant": "lean", "seed": s, "size": 1, "rep": rep, "correct": True, "totalTokens": 100})
    rep = sol.consistency_report(rows)
    assert rep["lean"]["all_correct"]["k"] == 2 and rep["naive"]["all_correct"]["k"] == 1
    assert rep["naive"]["consistent"]["k"] == 1 and rep["naive"]["mixed"]["k"] == 1
    assert sol.sum_ratio(rows, "naive", "lean") == 0.1


def test_named_ids_identifies_the_answer_for_the_spread_count():
    sys.path.insert(0, str(ROOT / "modules" / "05-observability-and-cost"))
    import run_determinism as rd
    assert rd.named_ids("It is off_004_46090207 at 113.27 USD") == "off_004_46090207"
    assert rd.named_ids("off_002_18282577 or off_004_46090207") == "off_002_18282577,off_004_46090207"
    assert rd.named_ids("no id") == "none"
    rows = [{"variant": "naive", "seed": 1, "size": 1, "rep": i, "correct": i < 3,
             "answer": "off_004_46090207" if i < 3 else "off_002_18282577"} for i in range(1, 6)]
    s = rd.summarize_determinism(rows, ["naive"])["per_variant"]["naive"]
    assert s["distinct_values"]["max"] == 2 and s["mixed"]["k"] == 1
