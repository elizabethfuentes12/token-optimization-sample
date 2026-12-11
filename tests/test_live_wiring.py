"""Wiring smoke test for the live path against a FAKE local server.

Skipped automatically when strands-agents is not installed. This proves that get_model(), a Strands
Agent, a tool round trip and usage_from_result work together. It does not test any real model.
"""

import sys
from pathlib import Path

import pytest

pytest.importorskip("strands")
sys.path.insert(0, str(Path(__file__).parent))

import fake_openai_server  # noqa: E402
from token_lab import get_model, usage_from_result  # noqa: E402


def test_agent_round_trip_reads_usage_and_sends_key(monkeypatch):
    from strands import Agent, tool

    server, url = fake_openai_server.start()
    try:
        monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
        monkeypatch.setenv("LLM_BASE_URL", url)
        monkeypatch.setenv("LLM_API_KEY", "test-key-not-real")

        @tool
        def search_flights(origin: str, destination: str, date: str) -> str:
            """Search flights."""
            return "offers: " + "x" * 400

        result = Agent(model=get_model(), tools=[search_flights], callback_handler=None)("find a flight")
        usage = usage_from_result(result)
        assert str(result).strip() == "done"
        assert usage["cycles"] == 2  # tool call cycle, then final answer
        assert usage["totalTokens"] > 0
        assert server.seen_auth and all(a == "Bearer test-key-not-real" for a in server.seen_auth)
    finally:
        server.shutdown()
