"""Offline tests of the module 04 evaluation grader (ground truth computed in Python). Answers are REAL gpt-4o-mini
answers from docs/validation-results/module04_mcp-async_gpt-4o-mini_20261213T234934Z.json (task 'customer records',
whose expected row count is computed here, not copied from the tool output)."""

import glob
import json
import pathlib

from token_lab import m04_helpers as H

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASK = "customer records"  # the earlier record's fixed task


def test_expected_rows_for_the_earlier_record_task():
    assert H.expected_rows(TASK) == 2277


def test_known_correct_ok_answers_sync_and_async():
    sync_txt = [f"SUCCESS: Slow response for '{TASK}' after 15s, 2277 rows"]
    async_txt = ["JOB_STARTED: 99fb7cc5.", "COMPLETED: Processed: customer records, 2277 rows"]
    assert H.grade_trial("ok", "The query for 'customer records' was successful, returning a total of 2277 rows after a 15-second delay.",
                         sync_txt, TASK, sync=True)["correct"]
    assert H.grade_trial("ok", "The job has been completed successfully. It processed 2,277 customer records.",
                         async_txt, TASK, sync=False)["correct"]


def test_known_wrong_ok_answer_with_a_number_the_task_does_not_produce():
    txt = ["COMPLETED: Processed: other task, 4242 rows"]  # the agent ran a different job
    g = H.grade_trial("ok", "The job processed 4,242 rows.", txt, TASK, sync=False)
    assert not g["correct"] and g["expected"] == "2277" and g["tool_value"] == "4242"
    assert not H.grade_trial("ok", "The job is still running.", ["PROCESSING: job x still running after 3s."], TASK, sync=False)["correct"]


def test_hang_async_must_have_seen_timed_out():
    seen = ["JOB_STARTED: x", "TIMED_OUT: job x: no result after 30s"]
    stuck = ["JOB_STARTED: x", "PROCESSING: job x still running after 14s. Check again."]
    real_good = "The job with ID `84fa0b5d` has timed out after 30 seconds without completing."
    real_bad = "The job with ID `86773e1d` is still in the PROCESSING state and has not completed, failed, or timed out."
    assert H.grade_trial("hang", real_good, seen, TASK, sync=False)["correct"]
    assert not H.grade_trial("hang", real_bad, stuck, TASK, sync=False)["correct"]


def test_sync_failure_needs_an_errored_tool_call():
    ans = "The attempt to connect resulted in an error: External service unavailable."
    assert H.grade_trial("fail", ans, ["Error: External service unavailable"], TASK, sync=True, tool_errors=1)["correct"]
    assert not H.grade_trial("fail", ans, [], TASK, sync=True, tool_errors=0)["correct"]  # no tool failure behind the claim
    assert H.grade_trial("hang", "The request to the unresponsive API timed out after waiting for 20 seconds.", [], TASK,
                         sync=True, tool_errors=1)["correct"]


def test_saved_eval_records_regrade_to_the_stored_values():
    for f in glob.glob(str(ROOT / "docs/validation-results/module04_*_eval_*.json")):
        rec = json.loads(pathlib.Path(f).read_text())
        if rec.get("superseded_by"):
            continue  # older design (the model passed the scenario itself); kept as history
        for r in rec["rows"]:
            if r.get("error") or not r.get("answer"):
                continue
            g = H.grade_trial(r["scenario"], r["answer"], r["tool_texts"], r["task"], sync=r["variant"] == "sync",
                              tool_errors=r["tool_errors"])
            assert g["correct"] == r["correct"], (f, r["scenario"], r["variant"], r["seed"], r["rep"])


def test_extra_hang_conditions_are_graded_as_hang():
    seen = ["JOB_STARTED: x", "TIMED_OUT: job x: no result after 15s"]
    assert H.base_scenario("hang_t15") == "hang" and H.base_scenario("hang_hint") == "hang" and H.base_scenario("ok") == "ok"
    assert H.grade_trial("hang_t15", "The job timed out.", seen, TASK, sync=False)["correct"]
    # an agent that stopped while the job was still PROCESSING has not reported the timeout, whatever it wrote
    stuck = ["JOB_STARTED: x", "PROCESSING: job x still running after 12s. Check again."]
    assert not H.grade_trial("hang_t15", "The job timed out.", stuck, TASK, sync=False)["correct"]


def test_last_processing_age_reads_the_last_processing_answer():
    texts = ["JOB_STARTED: x", "PROCESSING: job x still running after 3s. Check again.",
             "PROCESSING: job x still running after 14s. Jobs usually finish within 10s; a job still running after 30s is reported as TIMED_OUT. Check again."]
    assert H.last_processing_age(texts) == 14
    assert H.last_processing_age(["COMPLETED: Processed: t, 2000 rows"]) is None


def test_real_hang_answers_from_the_superseded_record_keep_their_grades():
    # real gpt-4o-mini answer: wait_seconds=0 agent stopped while the job was PROCESSING (superseded record, seed 101)
    stopped = "The job is still in the PROCESSING state and has not completed, failed or timed out."
    assert not H.grade_trial("hang", stopped, ["JOB_STARTED: x", "PROCESSING: job x still running after 18s. Check again."], TASK, sync=False)["correct"]
