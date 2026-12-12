"""Convert the MEASURED tokens of a saved validation record into dollars for a METERED model.

    python scripts/tokens_to_cost.py docs/validation-results/module06_flight-search-naive-vs-lean_qwen2.5_3b_20261212T014022Z.json \\
        --price-in 0.15 --price-out 0.60

Prices are USD per million tokens. Copy them from your provider's pricing page; the repository never
hard-codes them because they change (the 0.15 / 0.60 above are placeholders, not a quote).

Why this exists: the records come from open models running locally, which cost no tokens. The token
counts are still the real consumption of that harness, so a metered API would bill for them. This
script only multiplies measured counts by the price you give. It does not measure any metered model, and
a different model tokenizes differently, so treat the result as an estimate of cost, not a quote.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from token_lab.bench import cost_usd  # noqa: E402


def cost_table(record: dict, price_in: float, price_out: float) -> list[dict]:
    """Mean measured input/output tokens per variant and the dollars they would cost per run."""
    out = []
    rows = [r for r in record["rows"] if r.get("totalTokens", 0) > 0 and "variant" in r]
    for variant in dict.fromkeys(r["variant"] for r in rows):
        sel = [r for r in rows if r["variant"] == variant]
        mi = sum(r["inputTokens"] for r in sel) / len(sel)
        mo = sum(r["outputTokens"] for r in sel) / len(sel)
        out.append({"variant": variant, "n": len(sel), "input": mi, "output": mo,
                    "usd_per_run": cost_usd(mi, mo, price_in, price_out)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("record")
    ap.add_argument("--price-in", type=float, required=True, help="USD per million input tokens")
    ap.add_argument("--price-out", type=float, required=True, help="USD per million output tokens")
    args = ap.parse_args()
    record = json.loads(Path(args.record).read_text())
    env = record.get("environment", {})
    print(f"Record: {record.get('scenario')} on {env.get('model')} (N={env.get('runs')}); prices USD/Mtok in={args.price_in} out={args.price_out}")
    print(f"{'variant':<12}{'N':>3}{'mean in':>10}{'mean out':>10}{'USD per run':>14}")
    for r in cost_table(record, args.price_in, args.price_out):
        print(f"{r['variant']:<12}{r['n']:>3}{r['input']:>10,.0f}{r['output']:>10,.0f}{r['usd_per_run']:>14.6f}")
    print("\nThese are measured token counts times the price you supplied. No metered model was run.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
