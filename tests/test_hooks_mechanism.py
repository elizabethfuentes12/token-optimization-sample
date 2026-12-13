"""MECHANISM test for module 03 hooks, driven by a scripted fake model (not a real LLM).

A scripted model that repeats the same tool call is the only way to test the hooks deterministically,
because a real 3B model did not loop in our live run. These tests prove DebounceHook and LimitToolCounts
cancel calls as designed. They do NOT show how often real models loop or how many tokens hooks save.
"""

import sys
from pathlib import Path

import pytest

pytest.importorskip("strands")
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "modules" / "03-reasoning-loops"))

from scripted_model import ScriptedModel  # noqa: E402
from hooks import DebounceHook, LimitToolCounts  # noqa: E402

REPEATS = 5
SAME_CALL = ("search_flights", {"origin": "NYC", "destination": "PAR"})


def _agent(hooks, executed):
    from strands import Agent, tool

    @tool
    def search_flights(origin: str, destination: str) -> str:
        """Search flights."""
        executed.append((origin, destination))
        return "More results may be available."

    model = ScriptedModel([SAME_CALL] * REPEATS + ["done"])
    return Agent(model=model, tools=[search_flights], hooks=hooks, callback_handler=None), model


def test_without_hook_every_duplicate_call_runs():
    executed = []
    agent, model = _agent([], executed)
    agent("find flights")
    assert len(executed) == REPEATS
    assert model.calls == REPEATS + 1


def test_debounce_blocks_duplicates_after_two_executions():
    executed = []
    hook = DebounceHook(window_size=3)
    agent, _ = _agent([hook], executed)
    agent("find flights")
    assert len(executed) == 2  # first two run, the rest are cancelled before execution
    assert hook.get_stats()["blocked_calls"] == REPEATS - 2


def test_limit_tool_counts_caps_executions():
    executed = []
    agent, _ = _agent([LimitToolCounts({"search_flights": 3})], executed)
    agent("find flights")
    assert len(executed) == 3
