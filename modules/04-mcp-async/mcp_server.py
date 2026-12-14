"""MCP server that simulates slow, failing and unresponsive external APIs, plus the async handle fix.

Synchronous tools (the problem):
  fast_api          answers in 1 s
  slow_api          answers in 15 s; the caller is blocked the whole time
  failing_api       raises an error after 5 s
  unresponsive_api  accepts the call and never answers (300 s sleep)

Blocking job tool (the same work as ``start_long_job``, in one call):
  run_job_blocking  returns the result when the job finishes (about 10 s), raises an error (after 5 s) or never
                    answers, depending on the scenario the SERVER picked for this job

Async handle pair (the fix), every job reaches a terminal state:
  start_long_job    returns a job id right away; the job finishes in about 10 s, fails after 5 s or never finishes
  check_job_status  PROCESSING, COMPLETED, FAILED or TIMED_OUT. wait_seconds (0 to 10) waits inside the
                    call, so the agent needs fewer calls (each call costs a model turn, which costs tokens)

The outcome (ok, fail or hang) is chosen by the server, never by the model: ``pick_scenario`` reads the
``JOB_SCENARIO`` environment variable (set by the evaluation harness, invisible to the agent) or, if unset,
derives it from the task text. The tools take no scenario argument and no tool text reveals it.

Results carry a number derived from the task text (``result_rows``). A model cannot guess it, so an answer
that contains it provably came from the tool result.
"""

import asyncio
import hashlib
import os
import time
import uuid

from mcp.server import FastMCP

mcp = FastMCP("Timeout Scenarios Server", log_level="WARNING")

JOB_SECONDS = 10          # how long a normal background job takes
JOB_FAIL_AFTER = 5        # a "fail" job errors after this many seconds
JOB_TIMEOUT_SECONDS = float(os.environ.get("JOB_TIMEOUT_SECONDS", "30"))  # a job still processing after this is reported as timed_out
MAX_WAIT_SECONDS = 10     # longest check_job_status may wait in one call
POLL_INTERVAL = 0.5
SCENARIOS = ("ok", "fail", "hang")
# Set by the harness (environment), or None. The agent cannot read or set it.
FORCED_SCENARIO = os.environ.get("JOB_SCENARIO") or None
# 1 = a PROCESSING answer also says when a job that is still running will be reported TIMED_OUT.
PROCESSING_HINT = os.environ.get("PROCESSING_HINT", "") == "1"

# In-process job store. A real server would use a durable store (database, queue) shared by its workers.
# Finished jobs stay readable (asking twice returns the same answer); see test_harness_fixes.
JOBS: dict[str, dict] = {}


def pick_scenario(task: str) -> str:
    """The outcome of the job for ``task``: ``FORCED_SCENARIO`` if the harness set one, else derived from the task text
    (a stable hash, so the model can neither choose it nor learn it from the tool description)."""
    if FORCED_SCENARIO in SCENARIOS:
        return FORCED_SCENARIO
    return SCENARIOS[int(hashlib.sha1(f"scenario:{task}".encode(), usedforsecurity=False).hexdigest(), 16) % 3]


def result_rows(text: str) -> int:
    """A stable number (1000 to 9999) derived from the task text. Used to check an answer came from the tool."""
    return 1000 + int(hashlib.sha1(text.encode(), usedforsecurity=False).hexdigest(), 16) % 9000


# ── Synchronous tools: the problem ───────────────────────────────────────────

@mcp.tool(description="Fast API - responds in about 1 second")
async def fast_api(query: str) -> str:
    """Simulates a fast, reliable API."""
    await asyncio.sleep(1)
    return f"SUCCESS: Fast response for '{query}'"


@mcp.tool(description="Slow API - takes 15 seconds")
async def slow_api(query: str) -> str:
    """Simulates a slow external API (database query, file processing)."""
    await asyncio.sleep(15)
    return f"SUCCESS: Slow response for '{query}' after 15s, {result_rows(query)} rows"


@mcp.tool(description="Unresponsive API - accepts the request and never completes")
async def unresponsive_api(query: str) -> str:
    """Simulates an API that accepts a request but never answers: it neither succeeds nor fails."""
    await asyncio.sleep(300)  # 5 minutes, effectively forever for an agent
    return f"This will never be reached for '{query}'"


@mcp.tool(description="Failing API - returns an error after 5 seconds")
async def failing_api(query: str) -> str:
    """Simulates an external service that fails after doing some work."""
    await asyncio.sleep(5)
    raise Exception("External service unavailable (failed dependency)")


@mcp.tool(description="Process a long-running job and wait for its result. The call stays open until the job ends.")
async def run_job_blocking(task: str) -> str:
    """The blocking version of start_long_job + check_job_status: one call, open until the job ends."""
    scenario = pick_scenario(task)
    if scenario == "ok":
        await asyncio.sleep(JOB_SECONDS)
        return f"SUCCESS: Processed: {task}, {result_rows(task)} rows"
    if scenario == "fail":
        await asyncio.sleep(JOB_FAIL_AFTER)
        raise Exception("External service unavailable (failed dependency)")
    await asyncio.sleep(300)  # hang: the dependency never answers
    return f"This will never be reached for '{task}'"


# ── Async handle pair: the fix ───────────────────────────────────────────────

def _sweep_expired() -> None:
    """Mark jobs that ran past JOB_TIMEOUT_SECONDS as timed_out, so a stalled job never stays 'processing'."""
    now = time.monotonic()
    for job in JOBS.values():
        if job["status"] == "processing" and now - job.get("started", now) > JOB_TIMEOUT_SECONDS:
            job["status"] = "timed_out"
            job["error"] = f"no result after {JOB_TIMEOUT_SECONDS:g}s"
            if job.get("worker"):
                job["worker"].cancel()


@mcp.tool(description=(
    "Start a long-running job and return a job id immediately. "
    "Then call check_job_status with the job id until the status is no longer PROCESSING."
))
async def start_long_job(task: str) -> str:
    """Return a handle right away; the work runs in the background. The server decides how the job ends."""
    scenario = pick_scenario(task)

    job_id = str(uuid.uuid4())[:8]
    job = {"status": "processing", "task": task, "result": None, "error": None,
           "started": time.monotonic(), "worker": None}
    JOBS[job_id] = job

    async def work():
        if scenario == "ok":
            await asyncio.sleep(JOB_SECONDS)
            job["status"], job["result"] = "completed", f"Processed: {task}, {result_rows(task)} rows"
        elif scenario == "fail":
            await asyncio.sleep(JOB_FAIL_AFTER)
            job["status"], job["error"] = "failed", "external service unavailable"
        else:  # hang: the dependency never answers; _sweep_expired times it out
            await asyncio.sleep(3600)

    job["worker"] = asyncio.create_task(work())
    return f"JOB_STARTED: {job_id}. Call check_job_status with job_id='{job_id}'."


@mcp.tool(description=(
    "Check a job started with start_long_job. wait_seconds (0-10) waits up to that long for the job to finish "
    "before answering, so fewer calls are needed. Returns PROCESSING, COMPLETED, FAILED or TIMED_OUT."
))
async def check_job_status(job_id: str, wait_seconds: int = 0) -> str:
    """Report the job state."""
    wait = max(0, min(int(wait_seconds), MAX_WAIT_SECONDS))
    deadline = time.monotonic() + wait
    while True:
        _sweep_expired()
        job = JOBS.get(job_id)
        if job is None:
            return f"ERROR: job {job_id} not found"
        if job["status"] != "processing" or time.monotonic() >= deadline:
            break
        await asyncio.sleep(max(0.01, min(POLL_INTERVAL, deadline - time.monotonic())))

    status = job["status"]
    if status == "processing":
        age = f"still running after {time.monotonic() - job.get('started', 0):.0f}s"
        if PROCESSING_HINT:
            return (f"PROCESSING: job {job_id} {age}. Jobs usually finish within {JOB_SECONDS:.0f}s; a job still running "
                    f"after {JOB_TIMEOUT_SECONDS:g}s is reported as TIMED_OUT. Check again.")
        return f"PROCESSING: job {job_id} {age}. Check again."
    if status == "completed":
        return f"COMPLETED: {job['result']}"
    if status == "failed":
        return f"FAILED: job {job_id}: {job['error']}"
    return f"TIMED_OUT: job {job_id}: {job['error']}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
