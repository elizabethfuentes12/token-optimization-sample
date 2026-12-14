"""MCP server that simulates slow, failing and unresponsive external APIs, plus the async handle fix.

Synchronous tools (the problem):
  fast_api          answers in 1 s
  slow_api          answers in 15 s; the caller is blocked the whole time
  failing_api       raises an error after 5 s
  unresponsive_api  accepts the call and never answers (300 s sleep)

Async handle pair (the fix), every job reaches a terminal state:
  start_long_job    returns a job id right away; scenario 'ok' (about 10 s), 'fail' (error after 5 s)
                    or 'hang' (never finishes)
  check_job_status  PROCESSING, COMPLETED, FAILED or TIMED_OUT. wait_seconds (0 to 10) waits inside the
                    call, so the agent needs fewer calls (each call costs a model turn, which costs tokens)

Results carry a number derived from the task text (``result_rows``). A model cannot guess it, so an answer
that contains it provably came from the tool result.
"""

import asyncio
import hashlib
import time
import uuid

from mcp.server import FastMCP

mcp = FastMCP("Timeout Scenarios Server", log_level="WARNING")

JOB_SECONDS = 10          # how long a normal background job takes
JOB_FAIL_AFTER = 5        # a "fail" job errors after this many seconds
JOB_TIMEOUT_SECONDS = 30  # a job still processing after this is reported as timed_out
MAX_WAIT_SECONDS = 10     # longest check_job_status may wait in one call
POLL_INTERVAL = 0.5

# In-process job store. A real server would use a durable store (database, queue) shared by its workers.
# Finished jobs stay readable (asking twice returns the same answer); see test_harness_fixes.
JOBS: dict[str, dict] = {}


def result_rows(text: str) -> int:
    """A stable number (1000 to 9999) derived from the task text. Used to check an answer came from the tool."""
    return 1000 + int(hashlib.sha1(text.encode()).hexdigest(), 16) % 9000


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


# ── Async handle pair: the fix ───────────────────────────────────────────────

def _sweep_expired() -> None:
    """Mark jobs that ran past JOB_TIMEOUT_SECONDS as timed_out, so a stalled job never stays 'processing'."""
    now = time.monotonic()
    for job in JOBS.values():
        if job["status"] == "processing" and now - job.get("started", now) > JOB_TIMEOUT_SECONDS:
            job["status"] = "timed_out"
            job["error"] = f"no result after {JOB_TIMEOUT_SECONDS}s"
            if job.get("worker"):
                job["worker"].cancel()


@mcp.tool(description=(
    "Start a long-running job and return a job id immediately. "
    "scenario: 'ok' (finishes in about 10 s), 'fail' (errors after 5 s) or 'hang' (never finishes). "
    "Then call check_job_status with the job id until the status is no longer PROCESSING."
))
async def start_long_job(task: str, scenario: str = "ok") -> str:
    """Return a handle right away; the work runs in the background."""
    if scenario not in ("ok", "fail", "hang"):
        return f"ERROR: unknown scenario '{scenario}', use ok, fail or hang"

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
        return f"PROCESSING: job {job_id} still running after {time.monotonic() - job.get('started', 0):.0f}s. Check again."
    if status == "completed":
        return f"COMPLETED: {job['result']}"
    if status == "failed":
        return f"FAILED: job {job_id}: {job['error']}"
    return f"TIMED_OUT: job {job_id}: {job['error']}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
