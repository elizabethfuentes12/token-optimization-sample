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
