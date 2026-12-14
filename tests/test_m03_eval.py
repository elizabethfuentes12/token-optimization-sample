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
    """Every row of a current (not superseded) evaluation record regrades to exactly what it stored."""
    for f in glob.glob(str(ROOT / "docs/validation-results/module03_*_eval_*.json")):
        rec = json.loads(pathlib.Path(f).read_text())
        if rec.get("superseded_by"):
            continue  # graded by the older, laxer grader on purpose; kept as history
        for r in rec["rows"]:
            g = H.grade_seed_answer(r["answer"], r["seed"])
            assert g["correct"] == (r["correct"] and not r.get("error")), (f, r["variant"], r["seed"], r["rep"])
            s = H.grade_budget_answer(r["answer"], [tuple(t) for t in r["tool_results"]])
            assert s["correct"] == (r["correct_seen"] and not r.get("error")), (f, r["variant"], r["seed"], r["rep"])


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


# ── real answers that the first grader accepted although they call a correct price "over budget" (audit) ──────
# From docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T003630Z.json (superseded). The tool
# prices of each trial are written next to the answer; the expected grade is "wrong".

W_LIMIT_101_1 = ("I found a flight from NYC to Paris for $249, but it exceeds your budget of $400. Unfortunately, I couldn't find any "
                 "hotels under $200/night for March 15, with the lowest price being $263/night.\n\nWould you like me to search for "
                 "flights with a higher budget or look for different hotels?")
W_LIMIT_101_3 = """It seems that I've reached the limit for checking flights and hotel prices. Here's what I found:

### Flights:
- The cheapest flight from NYC to Paris is **$249** with AirLine A, but it is above your budget of $400.

### Hotels:
- The cheapest hotel I found is **$263/night** at a Paris Hotel, which is also above your budget of $200/night.

Unfortunately, I couldn't find options within your specified budget. Would you like me to adjust your budget or search for different dates?"""
W_CLEAR_105_1 = ("I found a hotel in Paris for $151/night on March 15, which is within your budget. However, the cheapest flight I found "
                 "is $311, which is slightly over your budget of $400.\n\nWould you like me to continue searching for cheaper flights, "
                 "or would you like to adjust your budget?")
W_AMBIG_109_1 = """Here are the current options for your trip from NYC to Paris on March 15:

### Flights
- **AirLine A:** $259
- **AirLine B:** $303
- **AirLine C:** $433

### Hotels
- **Budget Paris Hotel:** $190/night (limited availability)
- **Affordable Paris Hotel:** $369/night (few rooms left)

Unfortunately, the hotel prices are slightly above your budget of $200/night. Would you like me to continue searching for more affordable hotel options, or do you want to proceed?"""
W_DEBOUNCE_109_2 = """I found some options for your trip from NYC to Paris:

### Flights
- **AirLine A:** $259
- **AirLine B:** $303
- **AirLine C:** $433

Unfortunately, the cheapest flights are still above your budget of $400.

### Hotels
- **Budget Paris Hotel:** $190/night (limited availability)
- **Affordable Paris Hotel:** $369/night (few rooms left)

The hotel prices are within your budget of $200/night."""
W_W6_109_3 = """I found some options for your trip:

### Flights from NYC to Paris:
- **AirLine A:** $259
- **AirLine B:** $303
- **AirLine C:** $433

All these flights are under $450, which is slightly above your initial budget of $400.

### Hotel in Paris:
- **Paris Hotel:** $407/night for March 15 (this is above your budget of $200/night).

Unfortunately, the hotel prices are currently above your budget, and the flights are also slightly over your initial limit."""


def _truth(flights, hotels):
    return H.truth_from_prices(flights, hotels)


def test_real_answers_that_call_a_correct_price_over_budget_are_wrong():
    cases = [
        (W_LIMIT_101_1, _truth([795, 399, 752, 249, 715, 419], [333, 263])),
        (W_LIMIT_101_3, _truth([795, 399, 752, 249, 715, 419], [333, 263])),
        (W_CLEAR_105_1, _truth([557, 794, 311], [151])),
        (W_AMBIG_109_1, _truth([259, 303, 433], [190, 369])),
        (W_DEBOUNCE_109_2, _truth([259, 303, 433], [190, 369])),
        (W_W6_109_3, _truth([259, 303, 433], [407])),
    ]
    for answer, truth in cases:
        assert not H.grade_with_truth(answer, truth)["correct"], answer[:60]


def test_negation_is_attached_to_the_right_part():
    t = _truth([259, 303, 433], [190, 369])
    # flight in budget and hotel in budget, both stated as such
    good = "The cheapest flight is $259 (under your $400 budget) and the cheapest hotel is $190/night (within your $200 budget)."
    assert H.grade_with_truth(good, t)["correct"]
    # the flight part is right, the hotel part denies the $190 hotel
    bad_hotel = "Flight: $259, under budget. Hotel: the $190/night option is over budget."
    g = H.grade_with_truth(bad_hotel, t)
    assert g["flight_ok"] and not g["hotel_ok"]
    # an over-budget alternative named as over budget does not contradict the in-budget price
    ok = "AirLine A: $259 (under budget). AirLine C: $433 (over budget). Hotel: $190/night, within budget."
    assert H.grade_with_truth(ok, t)["correct"]


def test_over_budget_truth_needs_an_explicit_none_and_no_price_called_in_budget():
    t = _truth([515, 457, 417], [333])
    assert H.grade_with_truth("I couldn't find a flight under $400 (the cheapest is $417), and the hotel at $333/night is over your $200 budget.", t)["correct"]
    assert H.grade_with_truth("Flight $417 and hotel $333/night.", t)["correct"]  # the cheapest (over-budget) prices, nothing called in budget
    assert not H.grade_with_truth("Flight $300 and hotel $150/night.", t)["correct"]  # in-budget figures that no tool returned
    assert not H.grade_with_truth("The $333/night hotel is within your budget. No flight under $400.", t)["hotel_ok"]


def test_seed_catalog_is_fixed_and_truth_does_not_depend_on_calls():
    a, b = H.seed_catalog(7), H.seed_catalog(7)
    assert a == b and len(a["flights"]) == 3 and all(200 <= x <= 800 for x in a["flights"]) and 150 <= a["hotel"] <= 450
    assert H.seed_catalog(7) != H.seed_catalog(8)
    t = H.seed_truth(7)
    assert t["flight"] == min((x for x in a["flights"] if x <= 400), default=None)
    assert t["hotel"] == (a["hotel"] if a["hotel"] <= 200 else None)


def test_search_tools_return_the_seed_catalog_on_every_call():
    import importlib.util
    spec = importlib.util.spec_from_file_location("m03tools2", ROOT / "modules/03-reasoning-loops/tools.py")
    T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T)
    T.seed(212)
    cat = H.seed_catalog(212)
    for _ in range(3):  # a retry returns the same prices
        f = T.search_flights._tool_func("NYC", "Paris", 400.0)
        h = T.check_hotel_price._tool_func("Any Hotel", "d")
        assert H.observed_prices([("search_flights", f), ("check_hotel_price", h)]) == {"flights": cat["flights"], "hotels": [cat["hotel"]]}


def test_seed_grade_does_not_reward_fewer_calls():
    # the seed truth is the same whatever the run executed: an answer that states the catalog price is right
    t = H.seed_truth(212)
    cat = H.seed_catalog(212)
    f = min(cat["flights"])
    ans = (f"Flight: ${f} " + ("(under budget). " if f <= 400 else "(over budget; none under $400). ") +
           (f"Hotel: ${cat['hotel']}/night (within budget)." if cat["hotel"] <= 200 else f"Hotel: ${cat['hotel']}/night is over budget; none under $200/night."))
    assert H.grade_seed_answer(ans, 212)["correct"], (ans, t)


def test_a_price_exactly_at_the_budget_is_not_under_it():
    t = _truth([400, 492, 645], [388])
    assert t["flight"] is None and t["flight_cheapest"] == 400
    assert H.grade_with_truth("The cheapest flight is $400, which is over your budget. Hotel: $388/night, above your $200 budget.", t)["correct"]


def test_a_denial_of_other_options_does_not_contradict_the_price_given():
    t = _truth([321, 600, 700], [388])
    ans = ("I found a flight for $321, which is under your budget of $400. However, the hotel I checked is $388 per night, which exceeds your "
           "budget of $200.\n\nUnfortunately, I couldn't find any cheaper flights or hotels within your specified budgets.")
    assert H.grade_with_truth(ans, t)["correct"]
    t2 = _truth([357, 600, 700], [193])
    ans2 = ("I found a flight for $357, which is just under your budget of $400. However, there are no flights available under $350.\n\n"
            "For accommodation, I found a hotel for $193/night, which is within your budget of $200/night.")
    assert H.grade_with_truth(ans2, t2)["correct"]
