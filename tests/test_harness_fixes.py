"""Offline tests for fixes found during live validation (no model, no network)."""

import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).parent.parent
from token_lab import cost_usd, usage_or_estimate  # noqa: E402
from token_lab.bench import IncrementalRecord  # noqa: E402


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_incremental_record_survives_a_stopped_run(tmp_path):
    env = {"date_utc": "2030-01-01T00:00:00Z", "model": "m", "provider": "p", "server_version": "v",
           "runs": 5, "temperature": 0.0}
    rec = IncrementalRecord("s", env, tmp_path)
    rec.add({"variant": "naive", "totalTokens": 100, "correct": False})
    rec.add({"variant": "lean", "totalTokens": 20, "correct": True})
    # run is "killed" here: no finish(). The file must already hold both rows and say it is incomplete.
    saved = json.loads(rec.path.read_text())
    assert len(saved["rows"]) == 2 and saved["complete"] is False
    assert saved["summary"]["lean"]["correct"] == 1
    rec.finish()
    assert json.loads(rec.path.read_text())["complete"] is True


def test_usage_or_estimate_labels_its_source():
    reported = SimpleNamespace(metrics=SimpleNamespace(
        accumulated_usage={"inputTokens": 90, "outputTokens": 10, "totalTokens": 100},
        get_summary=lambda: {"total_cycles": 2}))
    silent = SimpleNamespace(metrics=SimpleNamespace(accumulated_usage={}, get_summary=lambda: {}))
    assert usage_or_estimate(reported, 7)["tokens"] == 100
    assert usage_or_estimate(reported, 7)["source"] == "server-reported"
    got = usage_or_estimate(silent, 7)
    assert got["tokens"] == 7 and got["source"].startswith("estimate")


def test_cost_usd_is_plain_arithmetic():
    assert cost_usd(1_000_000, 500_000, 2.0, 4.0) == pytest.approx(4.0)
    assert cost_usd(0, 0, 2.0, 4.0) == 0


def test_tokens_to_cost_uses_only_recorded_tokens():
    mod = _load(ROOT / "scripts" / "tokens_to_cost.py", "tokens_to_cost")
    record = {"rows": [
        {"variant": "naive", "inputTokens": 1000, "outputTokens": 100, "totalTokens": 1100},
        {"variant": "naive", "inputTokens": 3000, "outputTokens": 300, "totalTokens": 3300},
        {"variant": "lean", "inputTokens": 0, "outputTokens": 0, "totalTokens": 0},  # no usage: ignored
    ]}
    (row,) = mod.cost_table(record, 1.0, 2.0)
    assert row["variant"] == "naive" and row["n"] == 2 and row["input"] == 2000 and row["output"] == 200
    assert row["usd_per_run"] == pytest.approx((2000 * 1.0 + 200 * 2.0) / 1e6)


def test_check_setup_does_not_claim_a_key_for_ollama():
    mod = _load(ROOT / "scripts" / "check_setup.py", "check_setup")
    # an unrelated OPENAI_API_KEY in the shell ends up as cfg["api_key"]; it must not be reported for Ollama
    assert "not needed" in mod.credentials_message({"provider": "ollama", "api_key": "sk-unrelated"})
    assert "API key is set" in mod.credentials_message({"provider": "openai", "api_key": "sk-x"})


def test_module04_completed_job_can_be_read_twice():
    pytest.importorskip("mcp")
    srv = _load(ROOT / "modules" / "04-mcp-async" / "mcp_server.py", "mcp_server_04")
    srv.JOBS["abc"] = {"status": "completed", "task": "t", "result": "Processed: t"}
    first = asyncio.run(srv.check_job_status("abc"))
    second = asyncio.run(srv.check_job_status("abc"))
    assert first == second == "COMPLETED: Processed: t"
    assert asyncio.run(srv.check_job_status("nope")).startswith("ERROR")
