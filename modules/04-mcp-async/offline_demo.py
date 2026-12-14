"""Part A (no LLM, no API key, no cost): the job state machine and the polling cost, with a scripted poller.

Needs `pip install -r requirements.txt` only because mcp_server.py imports `mcp`; nothing is sent anywhere.
It scales the server's timings down (job 4 s, failure after 2 s, timeout 6 s) and drives check_job_status the
way an agent does: one call per model turn. TURN_SECONDS is the simulated model latency per turn, an
assumption of this demo, not a measurement of any model.

    python offline_demo.py        # about 40 s

What it shows: every job reaches a terminal state (COMPLETED, FAILED or TIMED_OUT) and the state is the same
every run, while the number of check calls (each one a model turn, so tokens) depends on wait_seconds.
"""

import asyncio
import time

import mcp_server as srv

srv.JOB_SECONDS, srv.JOB_FAIL_AFTER, srv.JOB_TIMEOUT_SECONDS = 4, 2, 6
TURN_SECONDS = 0.5


async def drive(scenario: str, wait_seconds: int):
    srv.FORCED_SCENARIO = scenario  # the harness decides the outcome; the tool itself takes no scenario
    t0 = time.perf_counter()
    started = await srv.start_long_job("customer records")
    to_handle = time.perf_counter() - t0
    job_id = started.split(":")[1].split(".")[0].strip()
    polls = 0
    while True:
        await asyncio.sleep(TURN_SECONDS)  # the model "thinks" between calls
        text = await srv.check_job_status(job_id, wait_seconds)
        polls += 1
        if not text.startswith("PROCESSING"):
            return text.split(":")[0], polls, to_handle, time.perf_counter() - t0, text


async def main():
    print(f"{'scenario':<9}{'wait_seconds':>13}{'polls':>7}{'to handle':>11}{'to result':>11}  terminal state")
    for scenario in ("ok", "fail", "hang"):
        for wait in (0, 2, 6):
            state, polls, th, tr, _ = await drive(scenario, wait)
            print(f"{scenario:<9}{wait:>13}{polls:>7}{th:>10.2f}s{tr:>10.1f}s  {state}")
    srv.JOBS.clear()


if __name__ == "__main__":
    asyncio.run(main())
