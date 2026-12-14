"""Module 02 offline tests: pure helpers, held-out set hygiene, and the hook MECHANISM on a scripted model.

The scripted model is not a language model: these tests prove the hook rewrites the tool registry before every
invocation of ONE long-lived agent. They say nothing about how well a real model picks tools.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "modules" / "02-tool-selection"))
sys.path.insert(0, str(Path(__file__).parent))

from token_lab import HashingEmbedder, ToolSelector
from token_lab.m02_helpers import (NO_TOOL, expected_set, is_correct, query_from_messages, recall_at_k,
                                   select_with_fallback, summarize_rows, tool_called)
from tools_pool import EXTRA_TOOL_DESCRIPTIONS, HELD_OUT_QUESTIONS, HELD_OUT_V1, QUESTIONS, SPECS


def test_query_from_messages_takes_last_user_text():
    msgs = [
        {"role": "user", "content": [{"text": "first"}]},
        {"role": "assistant", "content": [{"text": "answer"}]},
        {"role": "user", "content": [{"text": "second"}, {"toolResult": {}}]},
    ]
    assert query_from_messages(msgs) == "second"
    assert query_from_messages([]) == ""
    assert query_from_messages(None) == ""


def test_is_correct_uses_first_tool_only():
    assert is_correct(["a", "b"], "a")
    assert not is_correct(["b", "a"], "a")
    assert not is_correct([], "a")
    assert tool_called([]) == NO_TOOL and tool_called(["x", "y"]) == "x"


def _digest(obj):
    import hashlib
    import json
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def test_held_out_questions_are_new_and_expected_tools_exist():
    assert len(HELD_OUT_QUESTIONS) >= 30
    assert len(HELD_OUT_QUESTIONS) == len({q for q, _ in HELD_OUT_QUESTIONS})
    tuned = {q for q, _ in QUESTIONS}
    assert not tuned & {q for q, _ in HELD_OUT_QUESTIONS}
    assert all(t in EXTRA_TOOL_DESCRIPTIONS for _, e in QUESTIONS + HELD_OUT_QUESTIONS for t in expected_set(e))
    assert HELD_OUT_QUESTIONS[:len(HELD_OUT_V1)] == HELD_OUT_V1
    assert any(not isinstance(e, str) for _, e in HELD_OUT_QUESTIONS)  # multi-intent / ambiguous entries exist


def test_held_out_set_and_descriptions_are_frozen():
    """Pins the questions, their expected tools and the tool descriptions written BEFORE the evaluation. If this
    fails, someone edited a held-out question or a description; the held-out number no longer means anything."""
    assert _digest([[q, e if isinstance(e, str) else list(e)] for q, e in HELD_OUT_QUESTIONS]) == \
        "ea9b4962ae8dd50cd74bd034db090e194276ccf4f5a27d8bdb748c5ad1aed686"
    assert _digest(EXTRA_TOOL_DESCRIPTIONS) == "78e6e4bb7f81d31cdd4f68be9b675273e25480c3c6f36f255ad39803bd27b35f"
    assert _digest([[q, e] for q, e in QUESTIONS]) == "370312655d7758d22e5836d7ee5c9470088d197d3730d5e09ddc03cc69884781"


def test_expected_set_and_multi_tool_scoring():
    assert expected_set("a") == ("a",) and expected_set(("a", "b")) == ("a", "b")
    assert is_correct(["b", "x"], ("a", "b")) and not is_correct(["x", "a"], ("a", "b"))


def test_select_with_fallback_returns_all_when_unsure():
    sel = ToolSelector(SPECS, HashingEmbedder())
    names, best, fb = select_with_fallback(sel, "Is flight AV204 delayed or on time today?", 3, 0.35)
    assert len(names) == 3 and not fb and best >= 0.35
    names, best, fb = select_with_fallback(sel, "Should I tip the waiter in Germany?", 3, 0.99)
    assert fb and len(names) == len(SPECS)


def test_recall_is_monotonic_in_k():
    sel = ToolSelector(SPECS, HashingEmbedder())
    r = [recall_at_k(sel, HELD_OUT_QUESTIONS, k)[0] for k in (1, 3, 5, len(SPECS))]
    assert r == sorted(r) and r[-1] == len(HELD_OUT_QUESTIONS)


def test_summarize_rows_groups_by_variant_and_set():
    rows = [
        {"variant": "v", "set": "tune", "correct": True, "tool_called": "a", "totalTokens": 100},
        {"variant": "v", "set": "held_out", "correct": False, "tool_called": NO_TOOL, "totalTokens": 300},
    ]
    s = summarize_rows(rows)["v"]
    assert s["all"]["n"] == 2 and s["all"]["correct"] == 1 and s["all"]["mean_total_tokens"] == 200
    assert s["held_out"]["no_tool_called"] == 1 and s["tune"]["correct"] == 1


# ── hook mechanism (needs strands) ───────────────────────────────────────────────

pytest.importorskip("strands")
from scripted_model import ScriptedModel  # noqa: E402


class RecordingModel(ScriptedModel):
    """Remembers the tool names the agent offered on every model call."""

    def __init__(self, turns):
        super().__init__(turns)
        self.offered: list[list[str]] = []

    async def stream(self, messages, tool_specs=None, system_prompt=None, **kwargs):
        self.offered.append(sorted(s["name"] for s in (tool_specs or [])))
        async for ev in super().stream(messages, tool_specs, system_prompt, **kwargs):
            yield ev


def test_hook_rewrites_registry_on_a_long_lived_agent():
    from strands import Agent
    from semantic_hook import SemanticToolHook, make_tools

    tools = make_tools()
    assert len(tools) == 33
    hook = SemanticToolHook(tools, top_k=3)
    model = RecordingModel(["ok"])
    agent = Agent(model=model, tools=tools, hooks=[hook], callback_handler=None)

    agent("Is flight AV204 delayed or on time today?")
    assert len(model.offered[-1]) == 3 and "get_flight_status" in model.offered[-1]
    first = list(hook.last_selected)

    agent("How much is 200 USD in euros?")  # same agent, new request: the registry starts from the FULL list again
    assert len(model.offered[-1]) == 3 and "convert_currency" in model.offered[-1]
    assert hook.last_selected != first
    # the hook keeps its own copy of all 33, so nothing is lost for later requests
    assert len(hook.tools) == 33


def test_without_the_hook_all_tools_are_offered():
    from strands import Agent
    from semantic_hook import make_tools

    model = RecordingModel(["ok"])
    Agent(model=model, tools=make_tools(), callback_handler=None)("hello")
    assert len(model.offered[-1]) == 33


def test_fallback_hook_in_module_offers_all_tools_when_unsure():
    from strands import Agent
    from semantic_hook import FallbackToolHook, make_tools

    tools = make_tools()
    hook = FallbackToolHook(tools, top_k=3, min_score=0.99)
    model = RecordingModel(["ok"])
    Agent(model=model, tools=tools, hooks=[hook], callback_handler=None)("Should I tip the waiter in Germany?")
    assert len(model.offered[-1]) == 33 and hook.fallbacks == 1
    hook2 = FallbackToolHook(tools, top_k=3, min_score=0.0)
    model2 = RecordingModel(["ok"])
    Agent(model=model2, tools=tools, hooks=[hook2], callback_handler=None)("Is flight AV204 delayed or on time today?")
    assert len(model2.offered[-1]) == 3 and hook2.fallbacks == 0


def test_fallback_hook_solution():
    import importlib.util

    spec = importlib.util.spec_from_file_location("sol02h", ROOT / "solutions" / "02_hook_with_fallback.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    h0, f0, n = mod.held_out_report(min_score=0.0)
    h1, f1, _ = mod.held_out_report(min_score=0.35)
    assert f0 == 0 and f1 > 0 and h1 >= h0
    from strands import Agent
    from semantic_hook import make_tools

    tools = make_tools()
    hook = mod.make_hook_class()(tools, min_score=0.99, fallback_k=8)
    model = RecordingModel(["ok"])
    Agent(model=model, tools=tools, hooks=[hook], callback_handler=None)("Should I tip the waiter in Germany?")
    assert len(model.offered[-1]) == 8 and hook.fallbacks == 1


def test_tool_call_cap_cancels_after_limit():
    from strands import Agent
    from semantic_hook import ToolCallCap, make_tools

    cap = ToolCallCap(max_calls=2)
    model = RecordingModel([("get_timezone", {"query": "x"})] * 4 + ["done"])
    Agent(model=model, tools=make_tools(), hooks=[cap], callback_handler=None)("time?")
    assert cap.calls == 4 and cap.fired == 2
