"""The five variants of module 01, one agent each, all on the SAME seeded data and the SAME query.

  naive            the tool returns the full JSON; the model reads 200 events and counts them itself
  pointer          manual Memory Pointer Pattern (tools.py): data in agent.state, Python counts by pointer
  native           Strands ContextOffloader plugin (native_tools.py): ordinary fetch tool, plugin offloads the result.
                   Deprecated in Strands (removed in v2.0.0); kept so the current record can be reproduced
  context_manager  its GA replacement: context_manager with Offload.truncate + archive + retrieve_context,
                   same thresholds as native (800-token block, 200-token preview)
  selective        one tool that returns only the error counts (native_tools.py): Python counts

For `pointer` and `selective` the count comes from Python, not from the model reading events.
Every variant is scored against ground truth computed from the same generator.
"""

import json
import os
import time
from types import SimpleNamespace

os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from strands import Agent, tool

from token_lab import get_model, usage_from_result
from token_lab.m01_helpers import (APP, active_seed, DEFAULT_SEED, EVENTS_PER_HOUR, generate_log_events, grade_answer,
                                    set_active_seed, trial_truth)

DEFAULT_SIZE = 200  # events (2 hours); the evaluation uses sizes 100, 200 and 600


def hours_for(size: int) -> int:
    return size // EVENTS_PER_HOUR


def query_for(size: int) -> str:
    return (
        f"Fetch {hours_for(size)} hours of logs for '{APP}' and analyze the error patterns. "
        "How many ERROR events occurred in total, and which single service had the most ERROR events?"
    )


QUERY = query_for(DEFAULT_SIZE)
VARIANTS = ["naive", "pointer", "native", "context_manager", "selective"]
LABELS = {
    "naive": "naive (full JSON in context)",
    "pointer": "manual pointer (agent.state)",
    "native": "native ContextOffloader",
    "context_manager": "context_manager Offload.truncate",
    "selective": "selective tool (Python counts)",
}


def truth(seed: int = DEFAULT_SEED, size: int = DEFAULT_SIZE) -> dict:
    return trial_truth(seed, size, APP)


@tool
def naive_fetch_logs(app_name: str, hours: int = 2) -> str:
    """Fetch application logs. Returns the full raw JSON, no pointer."""
    return json.dumps(generate_log_events(app_name, hours, True, seed=active_seed()))


def build_agent(variant: str) -> Agent:
    model = get_model()
    if variant == "naive":
        return Agent(model=model, tools=[naive_fetch_logs])
    if variant == "pointer":
        from tools import analyze_error_patterns, fetch_application_logs
        # The 1.69 default is SlidingWindowConversationManager(window_size=40), what the records used.
        return Agent(model=model, tools=[fetch_application_logs, analyze_error_patterns])
    if variant == "native":
        from strands.storage import LocalFileStorage
        from strands.vended_plugins.context_offloader import ContextOffloader

        import native_tools
        import tempfile
        storage = LocalFileStorage(base_dir=tempfile.mkdtemp(prefix="m01-offload-"))
        return Agent(
            model=model,
            tools=[native_tools.fetch_application_logs],
            plugins=[ContextOffloader(storage=storage, max_result_tokens=800, preview_tokens=200)],
        )
    if variant == "context_manager":
        from strands.context_manager import ContextManager, Offload
        from strands.storage import LocalFileStorage

        import native_tools
        import tempfile
        storage = LocalFileStorage(base_dir=tempfile.mkdtemp(prefix="m01-archive-"))
        strategy = Offload.truncate("tool_results", {"preview_tokens": 200}).when(block_threshold=800)
        return Agent(
            model=model,
            tools=[native_tools.fetch_application_logs],
            context_manager=ContextManager(strategies=[strategy], archive={"storage": storage}),
        )
    if variant == "selective":
        import native_tools
        return Agent(model=model, tools=[native_tools.count_errors_by_service])
    raise ValueError(f"unknown variant {variant!r}")


def tool_names(agent: Agent) -> list[str]:
    return [b["toolUse"]["name"] for m in agent.messages for b in m.get("content", []) if isinstance(b, dict) and "toolUse" in b]


def run_variant(variant: str, seed: int = DEFAULT_SEED, size: int = DEFAULT_SIZE) -> dict:
    """One fresh agent, one query on the trial (seed, size). Returns MEASURED usage plus the graded answer."""
    set_active_seed(seed)
    t = truth(seed, size)
    agent = build_agent(variant)
    start = time.time()
    error = None
    try:
        response = agent(query_for(size))
    except Exception as exc:  # a run that crashes is a data point (wrong answer), not a reason to stop the benchmark
        response, error = None, f"{type(exc).__name__}: {str(exc)[:160]}"
    elapsed = time.time() - start
    # On an exception there is no result object, but the agent still holds the usage of the calls that were made.
    usage = usage_from_result(response or SimpleNamespace(metrics=agent.event_loop_metrics))
    answer = str(response) if response is not None else ""
    g = grade_answer(answer, t)
    return {
        "variant": variant,
        "seed": seed,
        "size": size,
        "inputTokens": usage["inputTokens"],
        "outputTokens": usage["outputTokens"],
        "totalTokens": usage["totalTokens"],
        "total_tokens": usage["totalTokens"],
        "cycles": usage["cycles"],
        "tool_calls": tool_names(agent),
        "seconds": round(elapsed, 1),
        "correct": g["correct"],
        "grade": g,
        "truth": {"total_errors": t["total_errors"], "top_services": t["top_services"]},
        "answer": answer.strip(),
        "error": error,
    }
