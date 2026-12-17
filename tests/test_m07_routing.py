"""Module 07 offline tests: missing usage is "not reported", the rule router is flagged as tuned, uncertain handling."""

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "modules" / "07-decision-routing"))

import routers  # noqa: E402
import run_routing  # noqa: E402


def test_rule_router_is_flagged_as_tuned_on_the_labels():
    assert routers.RuleRouter.tuned_on_labels is True


def test_missing_usage_is_not_reported_instead_of_zero():
    rows = [{"label": "small", "pred": "small", "routing_tokens": None, "seconds": 0.1},
            {"label": "large", "pred": "large", "routing_tokens": None, "seconds": 0.1}]
    s = run_routing.summarize(rows)
    assert s["routing_tokens_total"] is None and s["usage_reported"] is False
    assert run_routing._tokens(s) == "not reported"


def test_partial_usage_is_labelled_partial():
    rows = [{"label": "small", "pred": "small", "routing_tokens": 50, "seconds": 0.1},
            {"label": "small", "pred": "small", "routing_tokens": None, "seconds": 0.1}]
    s = run_routing.summarize(rows)
    assert s["routing_tokens_total"] == 50 and not s["usage_reported"] and "1/2" in run_routing._tokens(s)


def test_real_zero_tokens_of_the_rule_router_is_reported_as_zero():
    s = run_routing.summarize(run_routing.score(routers.RuleRouter(), runs=1))
    assert s["routing_tokens_total"] == 0 and s["usage_reported"] is True and run_routing._tokens(s) == "0"


def test_uncertain_answers_are_counted():
    rows = [{"label": "small", "pred": "large", "routing_tokens": None, "seconds": 0.1, "uncertain": True},
            {"label": "large", "pred": "large", "routing_tokens": None, "seconds": 0.1, "uncertain": False}]
    assert run_routing.summarize(rows)["uncertain_escalated"] == 1


def test_uncertain_effect_solution_shows_what_the_escalation_protects():
    spec = importlib.util.spec_from_file_location("gate07", ROOT / "solutions" / "07_confidence_gate.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    rows = [{"label": "large", "pred": "large", "uncertain": True}, {"label": "small", "pred": "large", "uncertain": True},
            {"label": "small", "pred": "small", "uncertain": False}]
    assert gate.uncertain_effect(rows, default="large") == {"uncertain": 2, "under_routed": 0, "over_routed": 1}
    assert gate.uncertain_effect(rows, default="small") == {"uncertain": 2, "under_routed": 1, "over_routed": 0}


# ---- held-out set (module 07 evaluation). Answers are REAL answers from
# docs/validation-results/module07_routing_gpt-4o-mini_eval_20261214T004022Z.json (gpt-4o-mini with the lean flight tool).
sys.path.insert(0, str(ROOT / "modules" / "05-observability-and-cost"))
import heldout  # noqa: E402
import run_heldout  # noqa: E402

REAL = {
    "H01": 'The cheapest flight from JFK to MIA on 2030-01-21 is offered by Sol Jet with an offer ID of **off_000_37455756** and a price of **$127.66**.\n',
    "H06_no_id": 'The cheapest flight from MEX to LAX on 2030-04-05 is offered by Sol Jet, priced at $135.11.\n',
    "H09": 'The cheapest flight from Miami (MIA) to Boston (BOS) on May 27, 2030, is operated by **Sol Jet** with a price of **$154.71**.\n',
    "H14": 'The cheapest flight from LAX to ORD on 2030-08-08 departs at 14:00.\n',
    "H19": 'The cheapest flights for each leg are as follows:\n\n1. **ORD to LAX on 2030-10-25**\n   - **Offer ID:** off_007_66940147\n   - **Airline:** Aero Norte\n   - **Price:** $131.59\n\n2. **JFK to BOS on 2030-11-07**\n   - **Offer ID:** off_000_81538188\n   - **Airline:** Pacific Air\n   - **Price:** $123.00\n\n**Total Price:** $131.59 + $123.00 = **$254.59**\n',
    "H22_wrong_leg": 'The cheapest flight from MIA to SFO on 2031-01-11 is with **Aero Norte** (offer_id: **off_007_85784648**) for **$128.93**.\n\nThe cheapest flight from BOS to SEA on 2031-01-24 is with **Costa Air** (offer_id: **off_001_59733576**) for **$138.73**.\n\nThe combined cost for both flights is **$267.66**.\n',
    "H29": 'The cheapest flight among all routes is from LHR to ATL on 2031-03-18, with an offer_id of **off_011_67800949** priced at $124.90.\n',
    "H33": 'The cheapest flight from SFO to DFW on 2030-03-22 costs $137.09, and the cheapest flight from MEX to LAX on 2030-04-05 costs $135.11. \n\nThe difference in cost is:\n\n\\[ |137.09 - 135.11| = 1.98 \\]\n\nSo, the absolute difference is **$1.98**.\n',
}
# H32 answers (eval record, gpt-4o-mini and gpt-4o) and the H06 answers after the request was fixed to ask for the offer_id
REAL["H32_small_lists_all"] = ('The lowest fares for each route are as follows:\n\n1. **BOS to ORD on 2030-02-03**: \n   - Offer ID: **off_011_06438809** (Costa Air, $143.73)\n\n'
                               '2. **LAX to SEA on 2030-02-17**: \n   - Offer ID: **off_000_42995938** (Pacific Air, $177.73)\n\n3. **DEN to ATL on 2030-03-09**: \n'
                               '   - Offer ID: **off_003_59575235** (Costa Air, $132.81)\n\nThe best offers are:\n- BOS to ORD: **off_011_06438809**\n'
                               '- LAX to SEA: **off_000_42995938**\n- DEN to ATL: **off_003_59575235**\n')
REAL["H32_large_commits"] = ('Here are the lowest fares for each route:\n\n1. BOS to ORD on 2030-02-03: $143.73 (Offer ID: off_011_06438809)\n2. LAX to SEA on 2030-02-17: $177.73 '
                             '(Offer ID: off_000_42995938)\n3. DEN to ATL on 2030-03-09: $132.81 (Offer ID: off_003_59575235)\n\nThe best offer overall is for the DEN to ATL route '
                             'with a fare of $132.81, and the offer ID is **off_003_59575235**.\n')
REAL["H06_fixed_small"] = 'The cheapest flight from MEX to LAX on 2030-04-05 is offered by Sol Jet with the following details:\n\n- **Offer ID:** off_000_50879469\n- **Price:** $135.11 USD\n'
H = {x["id"]: x for x in heldout.heldout()}


def test_heldout_set_size_balance_and_disjoint_from_tuned_set():
    items = heldout.heldout()
    assert len(items) == 48 and len({x["id"] for x in items}) == 48
    assert sum(x["label"] == "small" for x in items) == 24 and sum(x["checkable"] for x in items) == 36
    assert {x["text"] for x in items}.isdisjoint({t for _, t, _ in __import__("scenarios").LABELED})


def test_heldout_graders_known_correct_real_answers():
    for key, rid in (("H01", "H01"), ("H09", "H09"), ("H14", "H14"), ("H19", "H19"), ("H29", "H29"), ("H33", "H33")):
        assert heldout.grade(H[rid], REAL[key]), rid


def test_heldout_graders_known_wrong_real_answers():
    assert not heldout.grade(H["H06"], REAL["H06_no_id"])          # right price, no offer id
    assert not heldout.grade(H["H22"], REAL["H22_wrong_leg"])      # one leg has a wrong offer and price
    assert not heldout.grade(H["H01"], REAL["H09"])                 # a real answer for another request


def test_baselines_and_length_rule_are_fixed_and_cost_no_tokens():
    assert run_heldout.LENGTH_WORDS == 15
    short, long = "What is the capital of Peru?", " ".join(["word"] * 16)
    assert run_heldout.LengthRule().route(short)[0] == "small" and run_heldout.LengthRule().route(long)[0] == "large"
    assert run_heldout.AlwaysLarge().route(short)[0] == "large"
    s = run_heldout.router_stats(run_heldout.route_all(run_heldout.AlwaysLarge(), heldout_items()))
    assert s["over_routed"]["k"] == 24 and s["under_routed"]["k"] == 0 and s["accuracy"]["successes"] == 24


def heldout_items():
    return heldout.heldout()


def test_h32_lenient_false_positive_is_rejected_by_the_strict_grader():
    assert heldout.grade(H["H32"], REAL["H32_small_lists_all"], lenient=True)       # v1: right id appears somewhere
    assert not heldout.grade(H["H32"], REAL["H32_small_lists_all"])                 # v2: never picks the overall cheapest
    assert heldout.grade(H["H32"], REAL["H32_large_commits"])                       # a real answer that commits passes


def test_h06_text_asks_for_offer_id_and_fixed_answer_passes():
    assert "offer_id" in H["H06"]["text"] and "offer_id" not in heldout.H06_ORIGINAL_TEXT
    assert heldout.grade(H["H06"], REAL["H06_fixed_small"])
    assert not heldout.grade(H["H06"], REAL["H06_no_id"])


def test_fixed_record_regrades_to_the_documented_single_change():
    import glob
    import json
    path = sorted(glob.glob(str(ROOT / "docs" / "validation-results" / "module07_routing_gpt-4o-mini_eval2_*.json")))[-1]
    rec = json.loads(pathlib.Path(path).read_text())
    assert rec["notes"]["grader_changes"] == [{"id": "H32", "variant": "small", "from": True, "to": False}]
    for r in rec["rows"]:
        assert heldout.grade(H[r["id"]], r["answer"]) == r["correct"], r["id"]
    for r in rec["rows_h06_fixed"]:
        assert heldout.grade(H["H06"], r["answer"]) == r["correct"]
    assert "superseded_by" in json.loads((ROOT / "docs" / "validation-results" / rec["supersedes"]).read_text())
