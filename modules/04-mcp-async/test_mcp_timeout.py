"""
Module 04: MCP slow tools, synchronous call vs async handle (needs a key; see the module README).

    python test_mcp_timeout.py                 # N=1 per row, prints a table
    python test_mcp_timeout.py --runs 3 --save # N=3 and write docs/validation-results/module04_*.json

Per scenario (ok = job finishes in about 10 s, fail = errors after 5 s, hang = never finishes) the variants are.
The scenario is chosen by the SERVER (JOB_SCENARIO in its environment); the agent is never told which one it is in:
  sync          one blocking tool, run_job_blocking, with a 20 s caller timeout
  async_wait0   start_long_job, then the agent polls check_job_status(wait_seconds=0) until a terminal state
  async_wait10  same, polling with wait_seconds=10
Extra conditions of hang: hang_t15 (the server times a job out after 15 s) and hang_hint (PROCESSING says when the job will time out).

time_to_handle  seconds until the agent held a job id (async only)
time_to_result  seconds until the agent finished: for async this includes polling until COMPLETED/FAILED/TIMED_OUT
Tokens are MEASURED (provider usage). "correct" = the final answer contains the job's result (ok) or reports
the failure or timeout instead of claiming success (fail, hang); see token_lab/m04_helpers.py.
"""

import argparse
import os
import sys
import time
from datetime import timedelta
from pathlib import Path

os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from dotenv import load_dotenv
from mcp import StdioServerParameters, stdio_client
from strands import Agent
from strands.hooks import AfterToolCallEvent, BeforeToolCallEvent
from strands.tools.mcp import MCPAgentTool, MCPClient

from token_lab import get_model, resolve_config, usage_from_result
from token_lab import m04_helpers as H
from token_lab.bench import IncrementalRecord, environment_info

load_dotenv()

TOOL_TIMEOUT = timedelta(seconds=20)  # caller-side timeout for the synchronous unresponsive tool
POLL_CAP = 60                         # safety cap on check_job_status calls per run (reported as cap_hit)
TASK = "customer records"

# The agent is never told the scenario. The SERVER decides how the job ends (ok, fail or hang): the harness sets
# JOB_SCENARIO in the server's environment, which the model cannot see or change, and no prompt or tool text names it.
SYNC_PROMPT = ("Use run_job_blocking with task '{task}'. Do not retry. Report the job's result, or say that it failed or timed out.")
ASYNC_PROMPT = ("Use start_long_job with task '{task}'. Then call check_job_status with that job id "
                "and wait_seconds={w}, again and again, until the status is COMPLETED, FAILED or TIMED_OUT. "
                "Report the job's final result, or say that it failed or timed out.")
VARIANTS = ["sync", "async_wait0", "async_wait10"]
SCENARIOS = ["ok", "fail", "hang"]
# Extra conditions of the hang scenario where the server's timeout is reachable by an impatient agent.
CONDITIONS = {"hang_t15": {"JOB_TIMEOUT_SECONDS": "15"},   # the server times the job out after 15 s instead of 30 s
              "hang_hint": {"PROCESSING_HINT": "1"}}       # PROCESSING answers say when the job will be reported TIMED_OUT


def new_mcp_client(scenario: str = "", extra_env: dict | None = None):
    """Start the stdio server for one trial. ``scenario`` is the outcome the SERVER will use (hidden from the model)."""
    env = {"FASTMCP_LOG_LEVEL": "WARNING", **(extra_env or {})}
    if scenario:
        env["JOB_SCENARIO"] = H.base_scenario(scenario)
    return MCPClient(lambda: stdio_client(StdioServerParameters(command=sys.executable, args=["mcp_server.py"], env=env)))


class ToolLog:
    """Records each finished tool call (name, seconds since start, result text) and caps polling."""

    def __init__(self, t0):
        self.t0, self.calls, self.polls, self.cap_hit, self.waits, self.statuses = t0, [], 0, False, [], []

    def before(self, event: BeforeToolCallEvent):
        if event.tool_use["name"] == "check_job_status":
            self.polls += 1
            self.waits.append(event.tool_use["input"].get("wait_seconds", 0))
            if self.polls > POLL_CAP:
                self.cap_hit = True
                event.cancel_tool = "BLOCKED: polling cap reached for this run"

    def after(self, event: AfterToolCallEvent):
        text = " ".join(c.get("text", "") for c in (event.result or {}).get("content", []))
        self.calls.append((event.tool_use["name"], time.time() - self.t0, text))
        self.statuses.append((event.result or {}).get("status"))


def run_once(scenario: str, variant: str, model=None, seed: int | None = None) -> dict:
    """One MEASURED trial. ``seed`` picks the job payload (``H.task_for_seed``); None keeps the original fixed TASK."""
    model = model or get_model()
    task = TASK if seed is None else H.task_for_seed(seed)
    if variant == "sync":
        prompt, tool_timeout = SYNC_PROMPT.format(task=task), TOOL_TIMEOUT
    else:
        prompt, tool_timeout = ASYNC_PROMPT.format(task=task, w=0 if variant == "async_wait0" else 10), None
    start = time.time()
    log = ToolLog(start)
    error, answer, usage = None, "", {"inputTokens": 0, "outputTokens": 0, "totalTokens": 0, "cycles": 0}
    client = new_mcp_client(scenario, CONDITIONS.get(scenario))
    with client:
        allowed = {"run_job_blocking"} if variant == "sync" else {"start_long_job", "check_job_status"}
        tools = [MCPAgentTool(t.mcp_tool, client, timeout=tool_timeout) for t in client.list_tools_sync() if t.tool_name in allowed]
        agent = Agent(model=model, tools=tools, callback_handler=None)
        agent.hooks.add_callback(BeforeToolCallEvent, log.before)
        agent.hooks.add_callback(AfterToolCallEvent, log.after)
        try:
            response = agent(prompt)
            usage = usage_from_result(response)
            answer = str(response).strip()
        except Exception as e:  # noqa: BLE001 - the failure is the outcome of the scenario
            error = f"{type(e).__name__}: {e}"
    elapsed = time.time() - start
    texts = [t for _, _, t in log.calls]
    names = [n for n, _, _ in log.calls]
    handle_at = next((t for n, t, _ in log.calls if n == "start_long_job"), None)
    # a synchronous tool error or timeout is a tool result too; keep its text for grading
    row = {
        "scenario": scenario, "variant": variant, **usage,
        "wall_s": elapsed, "last_processing_age_s": H.last_processing_age(texts),
        "time_to_handle": round(handle_at, 1) if handle_at is not None else None,
        "time_to_result": round(elapsed, 1),
        "tool_calls": len(log.calls), "polls": H.poll_calls(names), "cap_hit": log.cap_hit,
        "terminal_state": H.terminal_state(texts), "wait_seconds_used": log.waits, "error": error, "answer": answer[:500],
    }
    row["correct"] = H.grade(H.base_scenario(scenario), answer, texts) if answer else False
    if seed is not None:  # evaluation trial: grade against the payload's expected result, computed in Python
        row.update({"seed": seed, "task": task, "tool_texts": texts,
                    "tool_errors": sum(1 for st in log.statuses if st == "error")})
        g = H.grade_trial(scenario, answer, texts, task, sync=(variant == "sync"), tool_errors=row["tool_errors"]) if answer else {"correct": False}
        row["correct"] = bool(g["correct"] and not error)
        row["expected_rows"] = g.get("expected")
    return row


def print_row(r):
    th = f"{r['time_to_handle']}s" if r["time_to_handle"] is not None else "-"
    print(f"{r['scenario']:<5}{r['variant']:<14}{r.get('run', 1):>4}{th:>8}{r['time_to_result']:>9}s{r['polls']:>6}"
          f"{r['tool_calls']:>7}{r['totalTokens']:>9,}  {r['terminal_state'] or '-':<10}{r['correct']}")


HEADER = f"{'scen':<5}{'variant':<14}{'run':>4}{'handle':>8}{'result':>10}{'polls':>6}{'calls':>7}{'tokens':>9}  {'state':<10}correct"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--save", action="store_true", help="write docs/validation-results/module04_*.json")
    ap.add_argument("--only", default="", help="comma list of scenarios (ok,fail,hang,hang_t15,hang_hint)")
    args = ap.parse_args()
    scens = [s for s in SCENARIOS + list(CONDITIONS) if (s in SCENARIOS and not args.only) or s in args.only.split(",")]
    model = get_model()
    rec = None
    if args.save:
        out = Path(__file__).resolve().parents[2] / "docs" / "validation-results"
        rec = IncrementalRecord("module04_mcp-async", environment_info(resolve_config(), args.runs), out)
        rec.record["details"] = {"tool_timeout_s": TOOL_TIMEOUT.seconds, "poll_cap": POLL_CAP, "task": TASK,
                                 "correct": "answer contains the job result (ok) or reports failure/timeout without "
                                            "claiming success (fail, hang); HEURISTIC, see token_lab/m04_helpers.py"}
    rows = []
    print(HEADER)
    for run in range(1, args.runs + 1):
        for s in scens:
            for v in VARIANTS:
                r = run_once(s, v, model)
                r["run"] = run
                rows.append(r)
                if rec:
                    rec.add(r)
                print_row(r)
    if rec:
        rec.record["details"]["per_scenario_variant"] = H.summarize(rows)
        print("saved", rec.finish())
