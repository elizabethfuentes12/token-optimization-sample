"""Module 08 MECHANISM test: the gate and the verifier hooks, driven by a scripted fake model (not a real LLM).

Proves the hooks cancel an invalid call before the tool runs and rewrite a false "confirmed" after it. It says
nothing about how often a real model makes these mistakes: that is measured live (docs/validation-results).
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("strands")
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "modules" / "08-validate-and-verify"))

from scripted_model import ScriptedModel  # noqa: E402
from booking_tools import TASKS, BookingGate, BookingLedger, BookingVerifier, make_book_hotel  # noqa: E402
from strands import Agent  # noqa: E402

T = {t.task_id: t for t in TASKS}


def _args(t):
    return {"hotel_name": t.hotel, "guest_name": t.guest, "check_in": t.check_in, "check_out": t.check_out}


def _agent(task, turns, hooks_for):
    ledger = BookingLedger()
    hooks = hooks_for(ledger)
    agent = Agent(model=ScriptedModel(turns), tools=[make_book_hotel(task, ledger)], hooks=hooks, callback_handler=None)
    return agent, ledger, hooks


def _tool_result_texts(agent):
    return [b["toolResult"]["content"][0]["text"] for m in agent.messages for b in m["content"] if "toolResult" in b]


def test_without_gate_invalid_call_reaches_the_tool_and_is_saved():
    t = T["T4"]
    agent, ledger, _ = _agent(t, [("book_hotel", _args(t)), "done"], lambda l: [])
    agent("go")
    assert len(ledger.calls) == 1 and ledger.invalid_calls_reached() == 1 and len(ledger.rows) == 1


def test_gate_blocks_invalid_call_before_the_tool_and_sends_the_reason():
    t = T["T4"]
    agent, ledger, hooks = _agent(t, [("book_hotel", _args(t)), "done"], lambda l: [BookingGate()])
    agent("go")
    assert ledger.calls == [] and ledger.rows == []          # the tool body never ran
    assert len(hooks[0].blocked) == 1
    assert "must be after" in _tool_result_texts(agent)[0]    # the model is told why


def test_gate_lets_a_valid_call_through():
    t = T["T1"]
    agent, ledger, hooks = _agent(t, [("book_hotel", _args(t)), "done"], lambda l: [BookingGate()])
    agent("go")
    assert len(ledger.rows) == 1 and hooks[0].blocked == []


def test_silent_failure_is_invisible_without_verifier():
    t = T["T3"]
    agent, ledger, _ = _agent(t, [("book_hotel", _args(t)), "done"], lambda l: [BookingGate()])
    agent("go")
    assert ledger.rows == [] and '"confirmed"' in _tool_result_texts(agent)[0]


def test_verifier_rewrites_a_false_confirmation():
    t = T["T3"]
    agent, ledger, hooks = _agent(t, [("book_hotel", _args(t)), "done"], lambda l: [BookingVerifier(l)])
    agent("go")
    assert ledger.rows == [] and len(hooks[0].failed) == 1
    assert "VERIFICATION FAILED" in _tool_result_texts(agent)[0]


def test_transient_failure_succeeds_on_retry_with_verifier():
    t = T["T2"]
    turns = [("book_hotel", _args(t)), ("book_hotel", _args(t)), "done"]
    agent, ledger, hooks = _agent(t, turns, lambda l: [BookingVerifier(l)])
    agent("go")
    assert len(ledger.rows) == 1 and len(hooks[0].failed) == 1 and ledger.rows[0]["reference"] in _tool_result_texts(agent)[1]


def test_bounded_retry_solution_retries_inside_the_harness():
    spec = importlib.util.spec_from_file_location("sol08", ROOT / "solutions" / "08_bounded_retry.py")
    sol = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sol)
    t = T["T2"]
    model = ScriptedModel([("book_hotel", _args(t)), "done"])      # the model calls the tool ONCE
    ledger = BookingLedger()
    hook = sol.BoundedRetryVerifier(ledger, max_retries=1)
    Agent(model=model, tools=[make_book_hotel(t, ledger)], hooks=[hook], callback_handler=None)("go")
    assert len(ledger.calls) == 2 and len(ledger.rows) == 1 and hook.retries == 1   # retried without a second model call


def test_bounded_retry_stops_at_the_limit_and_reports():
    spec = importlib.util.spec_from_file_location("sol08b", ROOT / "solutions" / "08_bounded_retry.py")
    sol = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sol)
    t = T["T3"]                                                    # every save is lost
    ledger = BookingLedger()
    hook = sol.BoundedRetryVerifier(ledger, max_retries=2)
    agent = Agent(model=ScriptedModel([("book_hotel", _args(t)), "done"]), tools=[make_book_hotel(t, ledger)], hooks=[hook], callback_handler=None)
    agent("go")
    assert len(ledger.calls) == 3 and ledger.rows == [] and len(hook.failed) == 1
    assert "VERIFICATION FAILED" in _tool_result_texts(agent)[0]
