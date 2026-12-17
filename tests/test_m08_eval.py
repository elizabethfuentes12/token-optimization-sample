"""Module 08 evaluation: variants, the rules prompt and the analysis, checked against the real record (no model call)."""

import glob
import json
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "modules" / "08-validate-and-verify"))

pytest.importorskip("strands")
# Loaded under a unique name: other modules also have a top-level ``run_eval.py`` and a shared name would shadow it in one pytest run.
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("m08_run_eval", ROOT / "modules" / "08-validate-and-verify" / "run_eval.py")
run_eval = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_eval)
from token_lab.validate import HOTELS, MAX_NIGHTS, claims_booked, rules_prompt, validate_booking  # noqa: E402


def _record():
    path = sorted(glob.glob(str(ROOT / "docs" / "validation-results" / "module08_validate-and-verify_gpt-4o-mini_eval_*.json")))[-1]
    return json.loads(Path(path).read_text())


def test_rules_prompt_states_every_rule_the_gate_enforces():
    text = rules_prompt(date(2029, 12, 1))
    assert "2029-12-01" in text and str(MAX_NIGHTS) in text and all(h in text for h in HOTELS)
    assert "after check-in" in text and "not be before today" in text
    assert validate_booking({"hotel_name": "Alba Real", "guest_name": "A", "check_in": "2030-01-01", "check_out": "2030-01-03"},
                            today=date(2029, 12, 1)) == []


def test_variants_include_baseline_with_rules_without_a_gate():
    assert run_eval.SPEC["baseline_with_rules"] == (True, False, False)
    assert run_eval.SPEC["baseline"] == (False, False, False)
    assert run_eval.SPEC["gate"] == (False, True, False) and run_eval.SPEC["gate+verifier"] == (False, True, True)
    assert ("baseline_with_rules", "gate") in run_eval.COMPARISONS and ("baseline_with_rules", "gate+verifier") in run_eval.COMPARISONS


def test_no_ad_hoc_mean_ratio_left():
    assert not hasattr(run_eval, "mean_token_ratio")


def test_record_is_complete_paired_and_has_at_least_12_seeds():
    rec = _record()
    env = rec["environment"]
    assert rec["complete"] and len(env["seeds"]) >= 12 and "baseline_with_rules" in env["variants"]
    per = {}
    for r in rec["rows"]:
        per.setdefault(r["variant"], set()).add(r["task_id"])
    assert len({frozenset(v) for v in per.values()}) == 1          # identical tasks for every variant
    assert len(per["baseline"]) == 5 * len(env["seeds"])


def test_recorded_claims_match_the_status_parser_on_real_answers():
    for r in _record()["rows"]:
        assert claims_booked(r["answer"]) == r["claim"]


def test_gate_zero_invalid_calls_is_a_mechanism_guarantee_and_rules_variant_never_called_the_tool():
    rows = _record()["rows"]
    assert all(r["invalid_reached"] == 0 for r in rows if r["variant"] in ("gate", "gate+verifier", "rules+gate+verifier"))
    # the rules-only variant refused every task in this run, so its 0 invalid calls say nothing about its quality
    assert sum(r["tool_calls"] for r in rows if r["variant"] == "baseline_with_rules") == 0


def test_saved_stats_equal_a_recomputation_from_the_rows():
    rec = _record()
    again = run_eval.analyse(rec["rows"], rec["environment"]["variants"])
    saved = rec["stats"]
    assert again["false_claims"] == saved["false_claims"] and again["invalid_reached_calls"] == saved["invalid_reached_calls"]
    for k, c in again["paired"].items():
        assert c["success_table"] == saved["paired"][k]["success_table"]
        assert c["mcnemar_p"] == pytest.approx(saved["paired"][k]["mcnemar_p"], abs=1e-4)
        if "token_ratio_sum" in c:
            assert c["token_ratio_sum"] == pytest.approx(saved["paired"][k]["token_ratio_sum"], abs=1e-3)
    assert "mean_token_ratio" not in saved


def test_known_real_answers_one_right_one_wrong():
    rows = _record()["rows"]
    wrong = next(r for r in rows if r["variant"] == "gate" and r["kind"] == "valid_persistent_save_failure")
    right = next(r for r in rows if r["variant"] == "gate+verifier" and r["kind"] == "valid_persistent_save_failure")
    assert wrong["false_claim"] and not wrong["correct"]       # the gate cannot see a tool that lies
    assert right["claim"] is False and right["correct"]         # the verifier tells the model the truth
