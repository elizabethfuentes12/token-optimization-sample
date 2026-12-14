"""Offline tests for the validation record helpers (no model, no network)."""

import json

from token_lab.bench import environment_info, summarize, to_markdown, write_record

ROWS = [
    {"variant": "naive", "totalTokens": 1000, "correct": True},
    {"variant": "naive", "totalTokens": 1200, "correct": True},
    {"variant": "lean", "totalTokens": 400, "correct": True},
    {"variant": "lean", "totalTokens": 0, "correct": False},
]


def test_summarize_reports_spread_and_missing_usage():
    s = summarize(ROWS)
    assert s["naive"]["mean_total_tokens"] == 1100 and s["naive"]["max_total_tokens"] == 1200
    assert s["naive"]["usage_reported"] is True
    assert s["lean"]["usage_reported"] is False and s["lean"]["correct"] == 1


def test_environment_never_contains_key_and_record_round_trips(tmp_path):
    cfg = {"provider": "openai_compatible", "model": "m/x", "base_url": None, "api_key": "SECRET", "temperature": 0.0}
    env = environment_info(cfg, runs=2)
    assert "SECRET" not in json.dumps(env) and env["server_version"] == "unknown"
    rec = {"scenario": "s", "environment": env, "rows": ROWS, "summary": summarize(ROWS)}
    path = write_record(rec, tmp_path)
    assert json.loads(path.read_text())["rows"] == ROWS
    assert "| naive | 2 |" in to_markdown(rec)


def test_file_tag_goes_between_model_and_timestamp_and_is_optional(tmp_path):
    from token_lab.bench import IncrementalRecord

    env = {"date_utc": "2030-01-02T03:04:05Z", "model": "m1"}
    tagged = IncrementalRecord("scn", env, tmp_path, file_tag="eval").path.name
    plain = IncrementalRecord("scn", env, tmp_path).path.name
    assert tagged == "scn_m1_eval_20300102T030405Z.json" and plain == "scn_m1_20300102T030405Z.json"


def test_server_version_refuses_non_http_schemes():
    from token_lab.bench import server_version

    assert server_version("file:///etc/passwd") is None
    assert server_version("ftp://example.com") is None
