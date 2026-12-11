import importlib.util
import pathlib

import pytest

from token_lab import HashingEmbedder, tool_spec

SOL = pathlib.Path(__file__).resolve().parent.parent / "solutions"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SOL / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pointer_break_even_exists():
    rows, first = load("01_pointer_threshold").break_even()
    assert first is not None and first <= 100


def test_safe_selector_falls_back_when_unsure():
    mod = load("02_selector_with_fallback")
    specs = [tool_spec(f"tool_{i}", f"does thing number {i}") for i in range(12)]
    sel = mod.SafeToolSelector(specs, HashingEmbedder())
    picked, best = sel.select_safe("zzzz qqqq xxxx", top_k=2, min_score=0.99, fallback_k=6)
    assert len(picked) == 6
    picked, _ = sel.select_safe("does thing number 3", top_k=2, min_score=0.1)
    assert len(picked) == 2


def test_budget_blocks_even_distinct_calls():
    g = load("03_total_call_budget").BudgetedGuard(max_calls=3)
    results = [g.check("t", i)[0] for i in range(5)]
    assert results == [True, True, True, False, False]


def test_namespaced_cache_does_not_leak():
    c = load("05_namespaced_cache").NamespacedCache(HashingEmbedder(), threshold=0.8)
    c.store("alice", "what is my balance", "100 USD")
    assert c.lookup("alice", "what is my balance")[0] == "100 USD"
    assert c.lookup("bob", "what is my balance")[0] is None
