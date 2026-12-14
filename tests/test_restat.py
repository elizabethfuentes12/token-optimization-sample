"""scripts/restat.py: stats_v2 is added, raw rows stay untouched, the verdict needs interval AND McNemar."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("restat", ROOT / "scripts" / "restat.py")
restat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(restat)


def _rows(n_seeds=10, a_right=1):
    rows = []
    for s in range(1, n_seeds + 1):
        rows.append({"variant": "a", "seed": s, "size": 0, "rep": 0, "correct": s <= a_right, "total_tokens": 1000})
        rows.append({"variant": "b", "seed": s, "size": 0, "rep": 0, "correct": True, "total_tokens": 100})
    return rows


def _record(rows):
    return {"scenario": "t", "environment": {"date_utc": "2026-01-01T00:00:00Z", "model": "m"}, "rows": rows,
            "summary": {"comparisons": {"a->b": {}}}, "complete": True}


def test_adds_stats_v2_and_leaves_rows_untouched():
    rec = _record(_rows())
    before = json.loads(json.dumps(rec["rows"]))
    out = restat.restat_record(rec)
    assert out["rows"] == before and rec["rows"] == before
    v2 = out["stats_v2"]
    assert v2["stats_version"]["sha256_12"] and v2["stats_version"]["date_utc"]
    c = v2["paired"]["a->b"]
    assert c["success_table"]["only_b"] == 9 and c["mcnemar_p"] < 0.05
    assert c["token_ratio_sum"] == 0.1 and c["token_ratio_sum_ci95"][1] < 1
    assert c["verdict"] == "more correct (interval above 0); fewer tokens"


def test_few_discordant_pairs_do_not_support_a_correctness_claim():
    # 3 discordant seeds: exact McNemar p = 0.25, so no "more correct" even if the interval is above 0
    out = restat.restat_record(_record(_rows(n_seeds=10, a_right=7)))
    c = out["stats_v2"]["paired"]["a->b"]
    assert c["mcnemar_p"] >= 0.05
    assert c["verdict"].startswith("no detectable change in correctness")


def test_restat_file_writes_in_place_and_keeps_tiny_p_values(tmp_path):
    path = tmp_path / "r.json"
    rec = _record(_rows(n_seeds=30, a_right=0))
    path.write_text(json.dumps(rec))
    restat.restat_file(path)
    saved = json.loads(path.read_text())
    assert saved["rows"] == rec["rows"]
    p = saved["stats_v2"]["paired"]["a->b"]["mcnemar_p"]
    assert 0 < p < 1e-6 and len(repr(p)) < 12
    restat.restat_file(path)  # running twice replaces stats_v2, does not stack
    assert json.loads(path.read_text())["rows"] == rec["rows"]


def test_dry_run_does_not_write(tmp_path):
    path = tmp_path / "r.json"
    path.write_text(json.dumps(_record(_rows())))
    mtime = path.read_text()
    restat.restat_file(path, dry_run=True)
    assert path.read_text() == mtime
