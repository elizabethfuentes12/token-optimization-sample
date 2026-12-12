"""Offline tests: no network, no API key, no LLM."""

import pytest

from token_lab import (
    ConfigError, DebounceGuard, HashingEmbedder, PointerStore, SemanticCache, ToolSelector,
    cached_call, count_tokens, replay, resolve_config, tool_spec,
)


# ── llm.py ────────────────────────────────────────────────────────────────────
def test_default_provider_is_openai_and_needs_key():
    with pytest.raises(ConfigError, match="OPENAI_API_KEY"):
        resolve_config({})


def test_openai_with_key():
    cfg = resolve_config({"OPENAI_API_KEY": "sk-test"})
    assert cfg["provider"] == "openai" and cfg["model"] == "gpt-4o-mini" and cfg["base_url"] is None


def test_ollama_needs_no_key_and_uses_local_endpoint():
    cfg = resolve_config({"LLM_PROVIDER": "ollama"})
    assert cfg["base_url"] == "http://localhost:11434/v1" and cfg["api_key"] == "not-needed"


def test_hf_requires_base_url():
    with pytest.raises(ConfigError, match="LLM_BASE_URL"):
        resolve_config({"LLM_PROVIDER": "hf", "LLM_API_KEY": "hf_x"})


def test_unknown_provider():
    with pytest.raises(ConfigError, match="Unknown"):
        resolve_config({"LLM_PROVIDER": "nope"})


def test_model_and_base_url_overrides():
    cfg = resolve_config({"LLM_PROVIDER": "vllm", "LLM_MODEL": "m", "LLM_BASE_URL": "http://h:1/v1"})
    assert cfg["model"] == "m" and cfg["base_url"] == "http://h:1/v1"


# ── pointer store ─────────────────────────────────────────────────────────────
def test_pointer_store_returns_pointer_for_large_payload():
    store = PointerStore(threshold_chars=100)
    payload = [{"i": i, "msg": "x" * 20} for i in range(50)]
    seen = store.put("logs", payload)
    assert "pointer 'logs'" in seen and len(seen) < 150
    assert store.get("logs") == payload
    assert store.savings(payload)["ratio_est"] > 10


def test_pointer_store_small_payload_passes_through():
    assert PointerStore(threshold_chars=1000).put("k", {"a": 1}) == '{"a": 1}'


def test_invalid_pointer():
    with pytest.raises(KeyError):
        PointerStore().get("missing")


# ── debounce ──────────────────────────────────────────────────────────────────
def test_debounce_blocks_third_identical_call():
    g = DebounceGuard(window=3, max_repeats=2)
    results = [g.check("search", {"q": "nyc"})[0] for _ in range(4)]
    assert results == [True, True, False, False]


def test_debounce_allows_different_inputs():
    r = replay([("search", {"q": i}) for i in range(6)])
    assert r == {"total": 6, "allowed": 6, "blocked": 0}


def test_replay_counts_loop():
    calls = [("check_price", "h1")] * 7
    r = replay(calls)
    assert r["allowed"] == 2 and r["blocked"] == 5


# ── semantic cache ────────────────────────────────────────────────────────────
def test_cache_hits_on_paraphrase_and_misses_on_unrelated():
    cache = SemanticCache(HashingEmbedder(), threshold=0.6)
    cache.store("What is the refund policy for flights?", "Refunds within 24 hours.")
    ans, sim = cache.lookup("what's the refund policy for flights")
    assert ans == "Refunds within 24 hours." and sim >= 0.6
    ans2, _ = cache.lookup("How do I reset my password?")
    assert ans2 is None


def test_cached_call_only_calls_model_on_miss():
    calls = []
    cache = SemanticCache(HashingEmbedder(), threshold=0.8)

    def model(q):
        calls.append(q)
        return "A"

    assert cached_call(cache, "capital of France?", model) == ("A", False)
    assert cached_call(cache, "capital of France?", model) == ("A", True)
    assert len(calls) == 1 and cache.stats()["hit_rate"] == 0.5


def test_ttl_expires_entries():
    now = [0.0]
    cache = SemanticCache(HashingEmbedder(), threshold=0.8, ttl_seconds=10, clock=lambda: now[0])
    cache.store("weather in Madrid today", "sunny")
    now[0] = 11
    assert cache.lookup("weather in Madrid today")[0] is None


# ── tool selection ────────────────────────────────────────────────────────────
def test_selector_picks_relevant_tool_and_saves_tokens():
    specs = [
        tool_spec("get_flight_status", "Check whether a flight is on time, delayed or cancelled."),
        tool_spec("get_hotel_amenities", "List the amenities a hotel offers such as pool and spa."),
        tool_spec("convert_currency", "Convert an amount of money into another currency."),
        tool_spec("get_visa_requirements", "Whether a traveler needs a visa to enter a country."),
        tool_spec("estimate_taxi_fare", "Estimate a taxi fare between two points."),
        tool_spec("get_weather_forecast", "Multi-day weather forecast for a city."),
    ]
    sel = ToolSelector(specs, HashingEmbedder())
    rep = sel.token_report("is my flight delayed or on time?", top_k=2)
    assert "get_flight_status" in rep["selected"]
    assert rep["tool_tokens_selected_est"] < rep["tool_tokens_all_est"]


def test_count_tokens_positive():
    assert count_tokens("hello world") >= 1


def test_missing_openai_key_message_is_actionable_and_never_leaks():
    from token_lab import ConfigError, resolve_config

    try:
        resolve_config({"LLM_PROVIDER": "openai"})
    except ConfigError as exc:
        msg = str(exc)
        assert "OPENAI_API_KEY" in msg and ".env.example" in msg and "ollama" in msg
    else:
        raise AssertionError("expected ConfigError")
    cfg = resolve_config({"OPENAI_API_KEY": "sk-test"})
    assert cfg["api_key"] == "sk-test"


def test_untouched_placeholder_counts_as_missing_key():
    import pytest

    from token_lab import ConfigError, resolve_config

    with pytest.raises(ConfigError):
        resolve_config({"OPENAI_API_KEY": "your-openai-api-key-here"})
