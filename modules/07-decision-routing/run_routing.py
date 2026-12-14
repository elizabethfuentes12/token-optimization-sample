"""Module 07: route every request to a large model vs route with a decision model.

Offline default: the rule stub only. Optional: --routers rule,llm,decider.
Only numbers produced by a run are printed or saved. Nothing here is a claim until a record exists.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from importlib import metadata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from routers import DeciderRouter, LLMRouter, RuleRouter  # noqa: E402
from scenarios import LABELED  # noqa: E402


def score(router, runs: int):
    rows = []
    for run in range(runs):
        for mod, text, label in LABELED:
            try:
                pred, toks, secs, extra = router.route(text)
                rows.append({"run": run, "module": mod, "label": label, "pred": pred, "routing_tokens": toks, "seconds": secs, **extra})
            except Exception as e:  # recorded, never dropped
                rows.append({"run": run, "module": mod, "label": label, "pred": None, "error": f"{type(e).__name__}: {e}"})
    return rows


def summarize(rows):
    ok = [r for r in rows if r.get("pred")]
    n = len(ok)
    acc = sum(r["pred"] == r["label"] for r in ok)
    under = sum(r["label"] == "large" and r["pred"] == "small" for r in ok)   # needed large, got small: quality risk
    over = sum(r["label"] == "small" and r["pred"] == "large" for r in ok)    # needed small, got large: wasted cost
    # routing_tokens is None when the backend returned no usage: that is "not reported", never 0.
    reported = [r["routing_tokens"] for r in ok if r.get("routing_tokens") is not None]
    return {"decisions": n, "errors": len(rows) - n, "correct": acc, "under_routed": under, "over_routed": over,
            "routed_large": sum(r["pred"] == "large" for r in ok),
            "uncertain_escalated": sum(bool(r.get("uncertain")) for r in ok),
            "routing_tokens_total": sum(reported) if reported else None,
            "routing_tokens_reported_for": f"{len(reported)}/{n}",
            "mean_seconds": (sum(r["seconds"] for r in ok) / n) if n else None,
            "usage_reported": bool(n) and len(reported) == n}


def _tokens(s):
    return "not reported" if s["routing_tokens_total"] is None else (
        str(s["routing_tokens_total"]) if s["usage_reported"] else f"{s['routing_tokens_total']} (reported for {s['routing_tokens_reported_for']} only)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--routers", default="rule")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--decider-path", default=os.environ.get("DECIDER_MODEL", "StrandsAgents/strands-decider-E2B-gemma4-v2-2611"))
    ap.add_argument("--save", help="write a JSON record to this directory")
    a = ap.parse_args()
    out = {"scenario": "routing", "n_requests": len(LABELED), "runs": a.runs,
           "labels": {"small": sum(x[2] == "small" for x in LABELED), "large": sum(x[2] == "large" for x in LABELED)},
           "labels_reviewed_by_owner": False, "routers": {}}
    for name in a.routers.split(","):
        r = {"rule": RuleRouter, "llm": LLMRouter}.get(name)
        router = r() if r else DeciderRouter(a.decider_path)
        rows = score(router, a.runs)
        info = {"decider": {"model": a.decider_path}, "llm": {"provider": os.environ.get("LLM_PROVIDER", "openai"),
                "model": getattr(router, "model_id", None)},
                "rule": {"tuned_on_labels": True}}.get(name, {})
        out["routers"][name] = {"summary": summarize(rows), "model": info, "rows": rows}
        s = out["routers"][name]["summary"]
        tuned = "  [rule written while reading these labels: a fit, NOT a result]" if getattr(router, "tuned_on_labels", False) else ""
        print(f"{name:8s} correct {s['correct']}/{s['decisions']}  under {s['under_routed']}  over {s['over_routed']}  "
              f"large-routed {s['routed_large']}  uncertain->large {s['uncertain_escalated']}  routing tokens {_tokens(s)}  "
              f"mean s {s['mean_seconds']}{tuned}")
    total = len(LABELED) * a.runs
    print(f"always-large baseline: {total}/{total} sent to the large model, {out['labels']['small'] * a.runs} of them labeled small (over-routed), 0 under-routed")
    out["environment"] = {"python": platform.python_version(), "os": f"{platform.system()} {platform.machine()}", "cpus": os.cpu_count(),
                          **{p: (metadata.version(p) if _has(p) else None) for p in ("strands-agents", "strands-decider", "torch", "transformers")}}
    if a.save:
        d = Path(a.save); d.mkdir(parents=True, exist_ok=True)
        from datetime import datetime, timezone
        tag = "_".join(out["routers"])
        model = next((v["model"].get("model") for v in out["routers"].values() if v["model"].get("model")), tag)
        p = d / f"module07_routing_{model}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
        p.write_text(json.dumps(out, indent=2, default=str) + "\n"); print("saved", p)


def _has(p):
    try:
        metadata.version(p); return True
    except metadata.PackageNotFoundError:
        return False


if __name__ == "__main__":
    main()
