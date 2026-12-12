import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "modules" / "07-decision-routing"
sys.path.insert(0, str(MOD))

import routers  # noqa: E402
import run_routing  # noqa: E402
from scenarios import LABELED  # noqa: E402


def test_labeled_set_is_balanced_enough():
    labels = [x[2] for x in LABELED]
    assert set(labels) == {"small", "large"} and len(LABELED) == 24
    assert {x[0] for x in LABELED} == {"01", "02", "03", "04", "05"}


def test_rule_router_is_offline_and_costs_no_tokens():
    rows = run_routing.score(routers.RuleRouter(), runs=1)
    s = run_routing.summarize(rows)
    assert s["decisions"] == 24 and s["errors"] == 0 and s["routing_tokens_total"] == 0


def test_summary_counts_under_and_over_routing():
    rows = [
        {"label": "large", "pred": "small", "routing_tokens": 5, "seconds": 0.1},
        {"label": "small", "pred": "large", "routing_tokens": 5, "seconds": 0.1},
        {"label": "small", "pred": "small", "routing_tokens": 5, "seconds": 0.1},
        {"label": "large", "pred": None, "error": "x"},
    ]
    s = run_routing.summarize(rows)
    assert (s["correct"], s["under_routed"], s["over_routed"], s["errors"]) == (1, 1, 1, 1)


def test_confidence_gate_removes_under_routing():
    spec = importlib.util.spec_from_file_location("gate", ROOT / "solutions" / "07_confidence_gate.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    rows = [{"label": "large", "pred": "small", "confidence": 0.86}, {"label": "small", "pred": "small", "confidence": 0.99}]
    by_t = {r["threshold"]: r for r in gate.sweep(rows)}
    assert by_t[0.0]["under_routed"] == 1 and by_t[0.9]["under_routed"] == 0 and by_t[0.9]["over_routed"] == 0
