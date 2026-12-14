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
            jid = _job_id(await srv.start_long_job("t", sc))
            out[sc] = (await srv.check_job_status(jid, 10)).split(":")[0]
        return out

    assert _run(go()) == {"ok": "COMPLETED", "fail": "FAILED", "hang": "TIMED_OUT"}


def test_wait_seconds_cuts_polling_calls(srv):
    async def polls(wait):
        jid = _job_id(await srv.start_long_job("t", "ok"))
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
        jid = _job_id(await srv.start_long_job("customer records", "ok"))
        a = await srv.check_job_status(jid, 10)
        b = await srv.check_job_status(jid)
        return a, b

    a, b = _run(go())
    assert a == b == f"COMPLETED: Processed: customer records, {srv.result_rows('customer records')} rows"
    assert 1000 <= srv.result_rows("x") <= 9999 and srv.result_rows("x") == srv.result_rows("x")


def test_unknown_job_and_unknown_scenario(srv):
    assert _run(srv.check_job_status("nope")).startswith("ERROR")
    assert _run(srv.start_long_job("t", "bogus")).startswith("ERROR")


def test_wait_seconds_is_clamped(srv):
    async def go():
        jid = _job_id(await srv.start_long_job("t", "ok"))
        return await srv.check_job_status(jid, 999)  # clamped to MAX_WAIT_SECONDS, job ends first

    assert _run(go()).startswith("COMPLETED")
