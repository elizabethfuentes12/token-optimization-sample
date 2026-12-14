"""Offline tests for module 04 grading helpers. Standard library only."""

from token_lab import m04_helpers as H

OK_TEXTS = ["JOB_STARTED: ab12cd34. Call check_job_status ...", "PROCESSING: job ab12cd34 still running after 3s. Check again.",
            "COMPLETED: Processed: customer records, 4733 rows"]


def test_result_value_and_terminal_state():
    assert H.result_value(OK_TEXTS) == "4733"
    assert H.terminal_state(OK_TEXTS) == "COMPLETED"
    assert H.terminal_state(OK_TEXTS[:2]) is None
    assert H.result_value(["SUCCESS: Slow response for 'x' after 15s, 8,120 rows"]) == "8120"


def test_ok_is_correct_only_if_answer_has_the_tool_result():
    assert H.grade("ok", "The job processed 4733 rows.", OK_TEXTS)
    assert not H.grade("ok", "The job is still running.", OK_TEXTS[:2])
    assert not H.grade("ok", "It processed 1234 rows.", OK_TEXTS)  # a guessed number fails


def test_fail_and_hang_must_not_claim_success():
    assert H.grade("fail", "The job failed: external service unavailable.", ["FAILED: job x: unavailable"])
    assert not H.grade("fail", "The job completed successfully.", ["FAILED: job x"])
    assert H.grade("hang", "The job timed out after 30 seconds.", ["TIMED_OUT: job x"])
    assert not H.grade("hang", "Done: processed successfully.", ["TIMED_OUT: job x"])


def test_correct_flag_is_not_inverted():
    # the old qwen record scored a run correct although it only saw PROCESSING: here that is False
    assert H.grade("ok", "The job is processing.", ["PROCESSING: job x"]) is False


def test_summarize_groups_and_skips_missing_values():
    rows = [{"scenario": "ok", "variant": "sync", "time_to_result": 15.0, "time_to_handle": None, "polls": 0,
             "tool_calls": 1, "totalTokens": 900, "correct": True},
            {"scenario": "ok", "variant": "sync", "time_to_result": 17.0, "time_to_handle": None, "polls": 0,
             "tool_calls": 1, "totalTokens": 1000, "correct": False}]
    s = H.summarize(rows)["ok/sync"]
    assert s["n"] == 2 and s["correct"] == 1
    assert s["time_to_result"]["mean"] == 16.0 and s["time_to_handle"] is None and s["totalTokens"]["max"] == 1000


def test_giving_up_while_processing_is_not_a_reported_timeout():
    # the answer mentions "failed, or timed out" only as a list of possibilities; the server never said TIMED_OUT
    texts = ["JOB_STARTED: x", "PROCESSING: job x still running after 20s. Check again."]
    assert not H.grade("hang", "The job is still PROCESSING and has not completed, failed, or timed out.", texts)
    assert H.grade("hang", "The job timed out after 30 seconds.", texts + ["TIMED_OUT: job x: no result after 30s"])
    assert not H.grade("fail", "The job failed.", texts)  # no FAILED state was ever seen


def test_expected_rows_matches_the_server_formula():
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location("srv04", pathlib.Path(__file__).resolve().parent.parent / "modules/04-mcp-async/mcp_server.py")
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    for seed in (1, 7, 101, 110):
        t = H.task_for_seed(seed)
        assert H.expected_rows(t) == srv.result_rows(t)
    assert len({H.expected_rows(H.task_for_seed(s)) for s in range(101, 111)}) == 10  # ten different payloads
