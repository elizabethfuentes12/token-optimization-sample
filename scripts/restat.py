#!/usr/bin/env python
"""Recompute the paired statistics of existing eval records with the CURRENT ``token_lab.stats``.

    python scripts/restat.py docs/validation-results/module01_context-overflow_*_eval_*.json [--dry-run]

The raw rows of a record are never changed. The new result goes under the key ``stats_v2`` (per-variant
summary, every comparison with the exact McNemar p-value, the sum token ratio with a cluster-bootstrap
interval by seed, and the verdict under evaluation-standard rules 6 and 8), stamped with the date and a
hash of ``stats.py``. The old numbers (``summary`` / ``stats``) stay in the file for comparison and are
marked superseded by ``stats_v2``. Running it again replaces ``stats_v2``.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import inspect
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from token_lab import stats  # noqa: E402
from token_lab.bench import round_floats  # noqa: E402


def stats_version() -> dict:
    src = inspect.getsourcefile(stats)
    return {"module": "token_lab.stats", "sha256_12": hashlib.sha256(Path(src).read_bytes()).hexdigest()[:12],
            "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "rules": "docs/evaluation-standard.md rules 6, 7, 8 (cluster bootstrap by seed, exact McNemar, sum ratio)"}


def _old_comparison_keys(record: dict) -> list[str]:
    for container in (record.get("summary", {}).get("comparisons"), record.get("stats", {}).get("paired")):
        if container:
            return list(container)
    return []


def _pairs(record: dict, variants: list[str]) -> list[tuple[str, str]]:
    keys = [k.split("->") for k in _old_comparison_keys(record)]
    pairs = [(a, b) for a, b in keys if a in variants and b in variants]
    if pairs:
        return pairs
    return [(variants[0], v) for v in variants[1:]]  # no earlier comparisons: baseline = first variant


def _comparison(rows: list[dict], a: str, b: str) -> dict:
    c = stats.paired(rows, a, b)
    c["verdict"] = stats.verdict(c)
    return c


def restat_record(record: dict) -> dict:
    """Return a copy of ``record`` with ``stats_v2`` added. Raises if the rows would change."""
    rows = record["rows"]
    variants = list(dict.fromkeys(r["variant"] for r in rows))
    out = copy.deepcopy(record)
    v2 = {"stats_version": stats_version(), "n_rows": len(rows),
          "seeds": sorted({r["seed"] for r in rows}), "by_variant": stats.summarize(rows), "paired": {}}
    for a, b in _pairs(record, variants):
        v2["paired"][f"{a}->{b}"] = _comparison(rows, a, b)
    by_size = record.get("summary", {}).get("comparisons_by_size")
    if by_size:  # module 01: the record also reports each size on its own
        v2["paired_by_size"] = {}
        for size in sorted({r["size"] for r in rows}):
            sub = [r for r in rows if r["size"] == size]
            for a, b in _pairs(record, variants):
                c = stats.paired(sub, a, b)
                if c.get("pairs"):
                    c["verdict"] = stats.verdict(c)
                    v2["paired_by_size"].setdefault(str(size), {})[f"{a}->{b}"] = c
    out["stats_v2"] = v2
    out["stats_v2_note"] = ("Recomputed from the raw rows with the stats version above. The older "
                            "'summary'/'stats' paired numbers (median ratio, no McNemar) are superseded by stats_v2.")
    assert out["rows"] == rows
    return out


def _restore_p(src, dst):
    if isinstance(src, dict):
        for k, v in src.items():
            if k == "mcnemar_p" and isinstance(v, float):
                dst[k] = float(f"{v:.3g}")
            else:
                _restore_p(v, dst[k])


def restat_file(path: Path, dry_run: bool = False) -> dict:
    record = json.loads(path.read_text())
    raw = restat_record(record)
    new = round_floats(raw)
    _restore_p(raw["stats_v2"], new["stats_v2"])
    if round_floats(record["rows"]) != new["rows"]:  # rows must be byte-for-byte what the run wrote
        raise RuntimeError(f"{path}: rows changed while rewriting; refusing to write")
    if not dry_run:
        path.write_text(json.dumps(new, indent=2) + "\n")
    return new["stats_v2"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("records", nargs="+", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    for p in a.records:
        v2 = restat_file(p, a.dry_run)
        print(p.name)
        for k, c in v2["paired"].items():
            tok = f" sum ratio {c['token_ratio_sum']:.3f} {c['token_ratio_sum_ci95']}" if "token_ratio_sum" in c else ""
            print(f"  {k}: p={c['mcnemar_p']:.4g}{tok} -> {c['verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
