"""The four variants of module 01, one agent each, all on the SAME seeded data and the SAME query.

  naive      the tool returns the full JSON; the model reads 200 events and counts them itself
  pointer    manual Memory Pointer Pattern (tools.py): data in agent.state, Python counts by pointer
  native     Strands ContextOffloader plugin (native_tools.py): ordinary fetch tool, plugin offloads the result
  selective  one tool that returns only the error counts (native_tools.py): Python counts

For `pointer` and `selective` the count comes from Python, not from the model reading events.
Every variant is scored against ground truth computed from the same generator.
"""

import json
import os
import time
from types import SimpleNamespace

os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from strands import Agent, tool
from strands.agent.conversation_manager import SlidingWindowConversationManager

from token_lab import get_model, usage_from_result
from token_lab.m01_helpers import DEFAULT_SEED, answer_correct, generate_log_events, ground_truth

APP, HOURS = "api-gateway", 2
QUERY = (
    f"Fetch {HOURS} hours of logs for '{APP}' and analyze the error patterns. "
    "How many ERROR events occurred in total, and which single service had the most ERROR events?"
)
VARIANTS = ["naive", "pointer", "native", "selective"]
LABELS = {
    "naive": "naive (full JSON in context)",
    "pointer": "manual pointer (agent.state)",
    "native": "native ContextOffloader",
    "selective": "selective tool (Python counts)",
}


def truth() -> dict:
    return ground_truth(generate_log_events(APP, HOURS, True, seed=DEFAULT_SEED))


@tool
def naive_fetch_logs(app_name: str, hours: int = 2) -> str:
    """Fetch application logs. Returns the full raw JSON, no pointer."""
    return json.dumps(generate_log_events(app_name, hours, True, seed=DEFAULT_SEED))


def build_agent(variant: str) -> Agent:
    model = get_model()
    if variant == "naive":
        return Agent(model=model, tools=[naive_fetch_logs])
    if variant == "pointer":
        from tools import analyze_error_patterns, fetch_application_logs
        return Agent(
            model=model,
            conversation_manager=SlidingWindowConversationManager(window_size=40),
            tools=[fetch_application_logs, analyze_error_patterns],
        )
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
    if variant == "selective":
        import native_tools
        return Agent(model=model, tools=[native_tools.count_errors_by_service])
    raise ValueError(f"unknown variant {variant!r}")


def tool_names(agent: Agent) -> list[str]:
    return [b["toolUse"]["name"] for m in agent.messages for b in m.get("content", []) if isinstance(b, dict) and "toolUse" in b]


def run_variant(variant: str) -> dict:
    """One fresh agent, one query. Returns MEASURED usage (server-reported) plus the correctness check."""
    t = truth()
    agent = build_agent(variant)
    start = time.time()
    error = None
    try:
        response = agent(QUERY)
    except Exception as exc:  # a run that crashes is a data point (wrong answer), not a reason to stop the benchmark
        response, error = None, f"{type(exc).__name__}: {str(exc)[:160]}"
    elapsed = time.time() - start
    # On an exception there is no result object, but the agent still holds the usage of the calls that were made.
    usage = usage_from_result(response or SimpleNamespace(metrics=agent.event_loop_metrics))
    answer = str(response) if response is not None else ""
    return {
        "variant": variant,
        "inputTokens": usage["inputTokens"],
        "outputTokens": usage["outputTokens"],
        "totalTokens": usage["totalTokens"],
        "cycles": usage["cycles"],
        "tool_calls": tool_names(agent),
        "seconds": round(elapsed, 1),
        "correct": answer_correct(answer, t),
        "answer": answer.strip(),
        "error": error,
    }
