"""Module 07 exercise solution: escalate to the large model when the router is not confident.

Under-routing (a hard request sent to the small model) costs quality; over-routing costs tokens.
A confidence gate trades a little cost for safety: below the threshold, send the request to "large".
"""


def gated(pred: str, confidence: float | None, threshold: float) -> str:
    if confidence is None or confidence < threshold:
        return "large"
    return pred


def uncertain_effect(rows: list[dict], default: str = "small") -> dict:
    """LLM router rows (no numeric confidence): the router answered "uncertain" and was escalated to large.
    What would the counts be if uncertain answers were routed to ``default`` instead? Computed offline from the
    saved rows; it shows what the escalation costs (over-routed) and what it protects (under-routed)."""
    alt = [default if r.get("uncertain") else r["pred"] for r in rows if r.get("pred")]
    ok = [r for r in rows if r.get("pred")]
    return {"uncertain": sum(bool(r.get("uncertain")) for r in ok),
            "under_routed": sum(r["label"] == "large" and p == "small" for r, p in zip(ok, alt)),
            "over_routed": sum(r["label"] == "small" and p == "large" for r, p in zip(ok, alt))}


def sweep(rows: list[dict], thresholds=(0.0, 0.5, 0.8, 0.9, 0.95)) -> list[dict]:
    """rows: per-request dicts with label, pred, confidence (as saved by run_routing.py)."""
    out = []
    for t in thresholds:
        g = [gated(r["pred"], r.get("confidence"), t) for r in rows]
        out.append({
            "threshold": t,
            "under_routed": sum(r["label"] == "large" and p == "small" for r, p in zip(rows, g)),
            "over_routed": sum(r["label"] == "small" and p == "large" for r, p in zip(rows, g)),
            "routed_large": sum(p == "large" for p in g),
        })
    return out


if __name__ == "__main__":
    import json
    import sys

    rec = json.load(open(sys.argv[1]))
    if "decider" in rec["routers"]:
        for row in sweep(rec["routers"]["decider"]["rows"]):
            print(row)
    if "llm" in rec["routers"]:  # no numeric confidence: only the uncertain flag
        rows = rec["routers"]["llm"]["rows"]
        print("as recorded (uncertain -> large):", uncertain_effect(rows, default="large"))
        print("if uncertain -> small:           ", uncertain_effect(rows, default="small"))
