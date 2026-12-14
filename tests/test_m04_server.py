"""Module 04 server state machine, called in-process with short timings. Needs `mcp` installed; no network, no model."""

import asyncio
import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("mcp")
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def srv():
    spec = importlib.util.spec_from_file_location("mcp_server_m04", ROOT / "modules" / "04-mcp-async" / "mcp_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.JOB_SECONDS, mod.JOB_FAIL_AFTER, mod.JOB_TIMEOUT_SECONDS, mod.POLL_INTERVAL = 0.2, 0.1, 0.4, 0.05
    return mod


def _job_id(text):
    return text.split(":")[1].split(".")[0].strip()


def _run(coro):
    return asyncio.run(coro)


def test_every_scenario_reaches_a_terminal_state(srv):
    async def go():
        out = {}
        for sc in ("ok", "fail", "hang"):
            srv.FORCED_SCENARIO = sc
            jid = _job_id(await srv.start_long_job("t"))
            out[sc] = (await srv.check_job_status(jid, 10)).split(":")[0]
        return out

    assert _run(go()) == {"ok": "COMPLETED", "fail": "FAILED", "hang": "TIMED_OUT"}


def test_wait_seconds_cuts_polling_calls(srv):
    async def polls(wait):
        srv.FORCED_SCENARIO = "ok"
        jid = _job_id(await srv.start_long_job("t"))
        n = 0
        while True:
            await asyncio.sleep(0.02)
            n += 1
            if not (await srv.check_job_status(jid, wait)).startswith("PROCESSING"):
                return n

    async def go():
        return await polls(0), await polls(10)

    p0, p10 = _run(go())
    assert p10 == 1 and p0 > p10


def test_result_carries_a_task_derived_number_and_can_be_read_twice(srv):
    async def go():
        srv.FORCED_SCENARIO = "ok"
        jid = _job_id(await srv.start_long_job("customer records"))
        a = await srv.check_job_status(jid, 10)
        b = await srv.check_job_status(jid)
        return a, b

    a, b = _run(go())
    assert a == b == f"COMPLETED: Processed: customer records, {srv.result_rows('customer records')} rows"
    assert 1000 <= srv.result_rows("x") <= 9999 and srv.result_rows("x") == srv.result_rows("x")


def test_unknown_job_and_unknown_scenario(srv):
    assert _run(srv.check_job_status("nope")).startswith("ERROR")
    assert _run(srv.check_job_status("nope", 5)).startswith("ERROR")


def test_wait_seconds_is_clamped(srv):
    async def go():
        srv.FORCED_SCENARIO = "ok"
        jid = _job_id(await srv.start_long_job("t"))
        return await srv.check_job_status(jid, 999)  # clamped to MAX_WAIT_SECONDS, job ends first

    assert _run(go()).startswith("COMPLETED")


def test_the_model_cannot_choose_or_see_the_scenario(srv):
    import inspect

    assert "scenario" not in inspect.signature(srv.start_long_job).parameters
    assert "scenario" not in inspect.signature(srv.run_job_blocking).parameters
    tools = asyncio.run(srv.mcp.list_tools())
    texts = " ".join(f"{t.name} {t.description}" for t in tools if t.name in ("start_long_job", "check_job_status", "run_job_blocking")).lower()
    assert "hang" not in texts and "never finishes" not in texts and "fail" not in texts.replace("failed", "")


def test_server_picks_the_scenario_from_the_task_when_not_forced(srv):
    srv.FORCED_SCENARIO = None
    picks = {srv.pick_scenario(f"customer records batch {s}") for s in range(300, 330)}
    assert picks == {"ok", "fail", "hang"}  # all three occur, stably derived from the text
    assert srv.pick_scenario("customer records batch 301") == srv.pick_scenario("customer records batch 301")
    srv.FORCED_SCENARIO = "hang"
    assert srv.pick_scenario("anything") == "hang"


def test_blocking_tool_matches_the_job_outcomes(srv):
    async def go():
        srv.FORCED_SCENARIO = "ok"
        ok = await srv.run_job_blocking("customer records")
        srv.FORCED_SCENARIO = "fail"
        try:
            await srv.run_job_blocking("t")
            failed = False
        except Exception:
            failed = True
        return ok, failed

    ok, failed = _run(go())
    assert ok == f"SUCCESS: Processed: customer records, {srv.result_rows('customer records')} rows" and failed


def test_processing_hint_states_the_deadline_only_when_asked(srv):
    async def go(hint):
        srv.PROCESSING_HINT = hint
        srv.JOB_TIMEOUT_SECONDS, srv.JOB_SECONDS = 5, 3
        srv.FORCED_SCENARIO = "hang"
        jid = _job_id(await srv.start_long_job("t"))
        return await srv.check_job_status(jid, 0)

    assert "reported as TIMED_OUT" not in _run(go(False))
    assert "reported as TIMED_OUT" in _run(go(True))
