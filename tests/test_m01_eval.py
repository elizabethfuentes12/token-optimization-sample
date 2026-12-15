"""Module 01 evaluation tests: trial truth, tie handling, and the grader on REAL answers from the previous
record (docs/validation-results/module01_context-overflow_gpt-4o-mini_20261213T223800Z.json, api-gateway seed 7)."""

import json
import pathlib
import sys

import pytest

from token_lab.m01_helpers import (APP, EVENTS_PER_HOUR, SERVICES, active_seed, generate_log_events, grade_answer,
                                    ground_truth, set_active_seed, trial_truth)
from token_lab.stats import paired

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Truth of that record: 54 ERROR events of 200, db-connector highest with 19.
OLD_TRUTH = {"total_errors": 54, "top_services": ["db-connector"]}

NAIVE_PARTIAL = 'To analyze the error patterns from the logs of the \'api-gateway\' service over the last 2 hours, we will count the total number of ERROR events and identify which service had the most ERROR events.\n\n### Total ERROR Events\n1. **Count of ERROR Events**: \n   - We will iterate through the logs and count the occurrences of events with the level "ERROR".\n\n2. **Count of ERROR Events by Service**:\n   - We will maintain a count of ERROR events for each service to determine which service had the most.\n\n### Analysis\nLet\'s perform the analysis based on the fetched logs.\n\n#### Total ERROR Events\n- Total ERROR events: **38**\n\n#### ERROR Events by Service\n- **api-gateway**: 8\n- **db-connector**: 14\n- **cache-layer**: 7\n- **auth-service**: 9\n\n### Conclusion\n- **Total ERROR Events**: 38\n- **Service with Most ERROR Events**: **db-connector** with 14 ERROR events.'

POINTER_OK = "In the last 2 hours, there were a total of **54 ERROR events** in the 'api-gateway' logs. \n\nThe service with the most ERROR events was the **db-connector**, which had **19 ERROR events**."

NATIVE_WRONG = "In the logs retrieved for the 'api-gateway' over the last 2 hours, the following analysis was conducted regarding ERROR events:\n\n### Total ERROR Events\n- **Total ERROR Events:** 38\n\n### ERROR Events by Service\nThe distribution of ERROR events by service is as follows:\n- **api-gateway:** 12 ERROR events\n- **db-connector:** 14 ERROR events\n- **cache-layer:** 8 ERROR events\n- **auth-service:** 4 ERROR events\n\n### Service with Most ERROR Events\n- **Service with the Most ERROR Events:** **db-connector** with 14 ERROR events.\n\n### Summary\n- Total ERROR events in the last 2 hours: **38**\n- Service with the most ERROR events: **db-connector** (14 events)."

SELECTIVE_OK = "In the last 2 hours of logs for the 'api-gateway':\n\n- **Total ERROR events:** 54\n- **Service with the most ERROR events:** `db-connector` with 19 ERROR events."


def test_real_correct_answers_pass():
    assert grade_answer(POINTER_OK, OLD_TRUTH)["correct"]
    assert grade_answer(SELECTIVE_OK, OLD_TRUTH)["correct"]


def test_real_wrong_answers_fail():
    # native: right service, wrong total (38 instead of 54)
    g = grade_answer(NATIVE_WRONG, OLD_TRUTH)
    assert not g["correct"] and not g["has_total"] and g["top_ok"]
    # naive partial answer: total 38 as well
    assert not grade_answer(NAIVE_PARTIAL, OLD_TRUTH)["correct"]
    # a crashed run has no answer
    assert not grade_answer("", OLD_TRUTH)["correct"]


def test_wrong_service_fails_even_with_right_total():
    assert not grade_answer("Total ERROR events: 54. The service with the most errors was auth-service.", OLD_TRUTH)["correct"]
    assert not grade_answer("54 errors. db-connector 19, auth-service 11.\nService with the most errors: auth-service", OLD_TRUTH)["correct"]


def test_heading_then_service_on_next_line():
    ans = "Total: 54\n### Service with the Most ERROR Events\n- **db-connector** with 19"
    assert grade_answer(ans, OLD_TRUTH)["correct"]


def test_tie_accepts_any_top_service():
    t = {"total_errors": 10, "top_services": ["auth-service", "db-connector"]}
    assert grade_answer("10 errors; most: db-connector", t)["correct"]
    assert grade_answer("10 errors; most: auth-service", t)["correct"]
    assert not grade_answer("10 errors; most: cache-layer", t)["correct"]


def test_trial_truth_matches_generator_and_varies_with_seed_and_size():
    t = trial_truth(3, 200)
    logs = generate_log_events(APP, 200 // EVENTS_PER_HOUR, True, seed=3)
    assert t == ground_truth(logs)
    assert t["total_events"] == 200
    assert trial_truth(3, 600)["total_events"] == 600
    assert trial_truth(3, 200) != trial_truth(4, 200)
    assert APP not in SERVICES  # an answer repeating the app name cannot be read as a service


def test_ties_are_reported_by_ground_truth():
    # Some (seed, size) pairs tie for the top service; truth lists every tied service, sorted.
    for seed in range(1, 40):
        t = trial_truth(seed, 100)
        assert t["top_services"] == sorted(t["top_services"])
        assert all(t["errors_by_service"][s] == t["top_count"] for s in t["top_services"])


def test_active_seed_drives_the_live_tools_data():
    sys.path.insert(0, str(ROOT / "modules" / "01-context-overflow"))
    try:
        import native_tools
        set_active_seed(5)
        a = native_tools.count_errors_by_service("payments", 1)
        set_active_seed(6)
        b = native_tools.count_errors_by_service("payments", 1)
        assert a != b
        set_active_seed(5)
        t = trial_truth(5, 100)
        assert json.loads(native_tools.count_errors_by_service("payments", 1))["total_errors"] == t["total_errors"]
    finally:
        set_active_seed(7)
        sys.path.pop(0)
    assert active_seed() == 7


def test_build_summary_pairs_variants_on_same_trials():
    sys.path.insert(0, str(ROOT / "modules" / "01-context-overflow"))
    try:
        from test_context_overflow import build_summary
    finally:
        sys.path.pop(0)
    rows = []
    for seed in range(1, 11):
        rows.append({"variant": "a", "seed": seed, "size": 100, "rep": 1, "correct": False, "total_tokens": 1000})
        rows.append({"variant": "b", "seed": seed, "size": 100, "rep": 1, "correct": True, "total_tokens": 100})
    s = build_summary(rows)
    assert s["by_variant"]["b"]["success"]["successes"] == 10
    rows += [{**r, "variant": "pointer" if r["variant"] == "b" else "naive"} for r in rows]
    s = build_summary(rows)
    assert s["comparisons"]["naive->pointer"]["pairs"] == 10
    assert s["comparisons_by_size"]["100"]["naive->pointer"]["verdict"].startswith("more correct")
    c = paired(rows, "a", "b")
    assert c["success_table"]["only_b"] == 10 and c["token_ratio_median"] == 0.1


@pytest.mark.filterwarnings("ignore:context_window_limit is not set")
def test_context_manager_variant_truncates_fetch_and_keeps_it_retrievable(monkeypatch):
    """MECHANISM test with a scripted model (not a real LLM): the oversized fetch result is cut to a preview
    with a reference, and retrieve_context reads the archived original back. Says nothing about correctness."""
    pytest.importorskip("strands")
    # build_agent imports native_tools lazily, so the path must stay set for the whole test.
    monkeypatch.syspath_prepend(str(ROOT / "modules" / "01-context-overflow"))
    monkeypatch.syspath_prepend(str(ROOT / "tests"))
    import variants as V
    from scripted_model import ScriptedModel
    script = [("fetch_application_logs", {"app_name": APP, "hours": 2}),
              ("retrieve_context", {"reference": "t1", "pattern": "db-connector"}), "done"]
    monkeypatch.setattr(V, "get_model", lambda: ScriptedModel(script))
    set_active_seed(7)
    agent = V.build_agent("context_manager")
    assert set(agent.tool_names) == {"fetch_application_logs", "retrieve_context"}
    agent("count the errors")
    results = ["".join(c.get("text", "") for c in b["toolResult"]["content"])
               for m in agent.messages for b in m["content"] if "toolResult" in b]
    raw = json.dumps(generate_log_events(APP, 2, True, seed=7))
    assert len(results[0]) < len(raw) // 20 and "[ref: t1]" in results[0]
    assert results[1].startswith("[1 match") and '"service": "db-connector"' in results[1]
