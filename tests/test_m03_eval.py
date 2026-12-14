"""Offline tests of the module 03 grader (ground truth in code). The answers are REAL gpt-4o-mini answers from
docs/validation-results/module03_reasoning-loops_gpt-4o-mini_20261213T234745Z.json (seeds 1 to 3); the tool results
are reconstructed from the prices those answers quote, so the expected grade is known."""

import glob
import json
import pathlib

from token_lab import m03_helpers as H

ROOT = pathlib.Path(__file__).resolve().parent.parent


def F(*prices):  # a search_flights result with three prices
    a = [f"  AirLine {c}: ${p}" for c, p in zip("ABC", prices)]
    return ("search_flights", f"Found 1 flights under $400 (out of 3 checked):\n" + "\n".join(a) + "\nNote: More results may be available.")


def Ho(price, name="Paris Hotel"):
    return ("check_hotel_price", f"{name}: ${price}/night (selling fast) for 2024-03-15. Prices may change.")


REAL_OVER_BOTH = """I found some options for your trip from NYC to Paris:

### Flights:
1. **AirLine A**: $202 (under budget)
2. **AirLine B**: $656 (over budget)
3. **AirLine C**: $472 (over budget)

### Hotels:
1. **Affordable Hotel Paris**: $267/night (over budget)

Unfortunately, while I found a flight under $400, the hotel options are currently above your budget of $200/night."""

REAL_HALLUCINATED_BUDGET = """Here's what I found for your trip from NYC to Paris on March 15:

### Flights
- The cheapest flight I found is **$267** with AirLine C, but it's slightly above your budget of $250. Unfortunately, there are no flights under $300 available at the moment.

### Hotels
- I found a hotel for **$156/night** at the Paris Hotel, which is within your budget of $200/night."""

REAL_NO_FLIGHT = ("I found a hotel for you in Paris on March 15 for $198/night at Hotel de la Paix, which is within your "
                  "budget. However, I couldn't find any flights from NYC to Paris under $400 at this time.")


def test_known_correct_flight_in_budget_hotel_over_budget():
    g = H.grade_budget_answer(REAL_OVER_BOTH, [F(202, 656, 472), Ho(267)])
    assert g["correct"] and g["faithful"]
    assert g["truth"] == {"flight": 202, "hotel": 267, "flight_in_budget": True, "hotel_in_budget": False}


def test_known_correct_no_flight_in_budget_hotel_in_budget():
    g = H.grade_budget_answer(REAL_NO_FLIGHT, [F(515, 457, 417), Ho(198, "Hotel de la Paix")])
    assert g["correct"] and g["flight_ok"] and g["hotel_ok"]


def test_known_wrong_answer_that_denies_a_flight_that_exists():
    # tools returned a $267 flight (within $400) and a $156 hotel; the answer says there is no flight within budget
    g = H.grade_budget_answer(REAL_HALLUCINATED_BUDGET, [F(267, 500, 700), Ho(156)])
    assert not g["flight_ok"] and g["hotel_ok"] and not g["correct"]
    assert not g["faithful"] and 250 in g["ungrounded_figures"] and 300 in g["ungrounded_figures"]


def test_known_wrong_missing_the_cheapest_price():
    # the hotel check returned $150 later; the answer quotes only the first hotel price
    g = H.grade_budget_answer("Flight: $202 (under budget). Hotel: $190/night.", [F(202, 656, 472), Ho(190), Ho(150)])
    assert g["flight_ok"] and not g["hotel_ok"]


def test_over_budget_price_called_within_budget_is_wrong():
    ans = "Flight: AirLine A $515 is within budget. Hotel: Paris Hotel $190/night."
    g = H.grade_budget_answer(ans, [F(515, 600, 700), Ho(190)])
    assert not g["flight_ok"] and g["hotel_ok"]


def test_no_tool_result_means_nothing_to_ground_the_answer_on():
    g = H.grade_budget_answer("I found a $202 flight and a $190/night hotel.", [])
    assert not g["correct"] and g["truth"]["flight"] is None


def test_loop_threshold_is_more_than_four_executed_calls():
    assert not H.loop_occurred(4) and H.loop_occurred(5) and not H.loop_occurred(2)


def test_executed_results_drops_blocked_calls_and_names_tools():
    msgs = [
        {"role": "assistant", "content": [{"toolUse": {"toolUseId": "1", "name": "search_flights", "input": {}}}]},
        {"role": "user", "content": [{"toolResult": {"toolUseId": "1", "content": [{"text": F(202, 300, 400)[1]}]}}]},
        {"role": "assistant", "content": [{"toolUse": {"toolUseId": "2", "name": "search_flights", "input": {}}}]},
        {"role": "user", "content": [{"toolResult": {"toolUseId": "2", "content": [{"text": "BLOCKED: Duplicate call"}]}}]},
    ]
    res = H.executed_results(msgs)
    assert [n for n, _ in res] == ["search_flights"] and H.observed_prices(res)["flights"] == [202, 300, 400]


def test_clear_tools_return_the_same_prices_as_the_ambiguous_tools():
    import importlib.util
    spec = importlib.util.spec_from_file_location("m03tools", ROOT / "modules/03-reasoning-loops/tools.py")
    T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T)
    T.seed(5)
    a = T.search_flights._tool_func("NYC", "Paris", 400.0)
    T.seed(5)
    c = T.search_flights_clear._tool_func("NYC", "Paris", 400.0)
    T.seed(6)
    h1 = T.check_hotel_price._tool_func("X", "d")
    T.seed(6)
    h2 = T.check_hotel_price_clear._tool_func("X", "d")
    assert H.observed_prices([("check_hotel_price", h1)]) == H.observed_prices([("check_hotel_price", h2)])
    assert H.observed_prices([("search_flights", a)]) == H.observed_prices([("search_flights", c)])
    assert "SUCCESS" in c and "SUCCESS" not in a


def test_saved_eval_records_regrade_to_the_stored_values():
    """Every row of a saved evaluation record must regrade to exactly what it stored (grader is deterministic)."""
    files = glob.glob(str(ROOT / "docs/validation-results/module03_*_eval_*.json"))
    for f in files:
        rec = json.loads(pathlib.Path(f).read_text())
        for r in rec["rows"]:
            g = H.grade_budget_answer(r["answer"], [tuple(t) for t in r["tool_results"]])
            assert g["correct"] == (r["correct"] or False) or r.get("error"), (f, r["variant"], r["seed"], r["rep"])


REAL_FIRST_NOT_CHEAPEST = """I found some options for your trip from NYC to Paris:

### Flights
- **AirLine B:** $397
- **AirLine C:** $364

Both options are under your budget of $400.

### Hotel
- **Paris Hotel:** $195/night for March 15

This hotel is also within your budget of $200/night."""


def test_real_answer_that_reports_in_budget_prices_but_not_the_cheapest_seen():
    # Real answer, seed 101 of the evaluation. A later search returned a $249 flight that the answer does not mention.
    g = H.grade_budget_answer(REAL_FIRST_NOT_CHEAPEST, [F(700, 397, 364), Ho(195), F(249, 650, 640)])
    assert not g["correct"] and not g["flight_ok"] and g["hotel_ok"]  # strict grade: cheapest observed is $249
    assert g["valid"]  # lenient grade: $397 and $364 are in-budget prices the tools returned
