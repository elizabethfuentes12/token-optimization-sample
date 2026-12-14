"""MECHANISM tests for module 03 (scripted fake model, not a language model; needs strands-agents).

They prove the hooks cancel calls as designed and that counts are identical across runs when the model
repeats the same call. They say nothing about how often a real model loops.
"""

import sys
from pathlib import Path

import pytest

pytest.importorskip("strands")
MOD = str(Path(__file__).parent.parent / "modules" / "03-reasoning-loops")
sys.path.insert(0, MOD)

from hooks import DebounceHook, LimitToolCounts  # noqa: E402
from loop_scripted_model import ScriptedModel  # noqa: E402
import tools as T  # noqa: E402
from token_lab import m03_helpers as H  # noqa: E402


def _run(hooks, turns):
    from strands import Agent, tool

    executed = []

    @tool
    def search_flights(destination: str) -> str:
        """Search flights."""
        executed.append(destination)
        return "More results may be available."

    agent = Agent(model=ScriptedModel(turns), tools=[search_flights], hooks=hooks, callback_handler=None)
    agent("go")
    return agent, executed


SAME = [("search_flights", {"destination": "PAR"})] * 6 + ["done"]


def test_debounce_max_repeats_parameter_is_used():
    for repeats in (1, 2, 3):
        hook = DebounceHook(window_size=6, max_repeats=repeats)
        _, executed = _run([hook], SAME)
        assert len(executed) == repeats
        assert hook.get_stats()["blocked_calls"] == 6 - repeats


def test_counts_identical_across_repeated_runs():
    outcomes = set()
    for _ in range(3):
        hook = DebounceHook(window_size=3)
        agent, executed = _run([hook], SAME)
        outcomes.add((len(executed), hook.get_stats()["blocked_calls"], H.executed_vs_blocked(agent.messages)["blocked"]))
    assert outcomes == {(2, 4, 4)}


def test_limit_reports_executed_and_blocked_separately():
    hook = LimitToolCounts({"search_flights": 2})
    turns = [("search_flights", {"destination": d}) for d in ("PAR", "LON", "TYO")] + ["done"]
    agent, executed = _run([hook], turns)
    assert executed == ["PAR", "LON"]  # Tokyo never ran
    assert hook.get_stats() == {"attempted": 3, "executed": 2, "blocked": 1}
    assert hook.tool_counts == {"search_flights": 3}  # attempts, the number the old display showed as "calls"
    assert H.executed_vs_blocked(agent.messages) == {"requested": 3, "executed": 2, "blocked": 1}


def test_limit_does_not_block_below_the_cap():
    hook = LimitToolCounts({"search_flights": 5})
    _, executed = _run([hook], SAME)
    assert len(executed) == 5 and hook.get_stats()["blocked"] == 1


def test_tools_are_seeded():
    def draw():
        T.seed(7)
        return [T._randbelow(100) for _ in range(5)]

    assert draw() == draw()
