"""Print the module 09 tables (README rows) from the saved record. Nothing is retyped: every number comes from the JSON.

    python make_table.py                    # module README table and the one row for the top-level README
    python make_table.py <record.json>
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PATTERN = "module09_graph-instead-of-guessing_gpt-4o-mini_eval_*.json"
LABEL = {
    "vector->graph": "graph tool (harness-written Cypher templates) vs vector RAG, top-5 chunks",
    "vector_k20->graph": "graph tool vs vector RAG with top-20 chunks",
    "vector->vector_k20": "vector RAG, top-20 instead of top-5 chunks",
    "graph->graph_cypher": "model-written read-only Cypher vs the graph tool",
    "vector->graph_cypher": "model-written read-only Cypher vs vector RAG, top-5 chunks",
}
BASE = {"vector": "vector top-5", "vector_k20": "vector top-20", "graph": "graph tool", "graph_cypher": "model-written Cypher"}


def latest(directory: Path | None = None) -> Path:
    return Path(sorted(glob.glob(str((directory or ROOT / "docs" / "validation-results") / PATTERN)))[-1])


def ksn(s: dict) -> str:
    lo, hi = s["ci95"]
    return f"{s['successes']}/{s['n']} ({lo * 100:.0f}% to {hi * 100:.0f}%)"


def fmt_p(p: float) -> str:
    return "<0.001" if p < 0.001 else f"{p:.3f}" if p < 0.1 else f"{p:.2f}"


def r3(x: float) -> str:
    """Three significant digits; ratios at or above 1 keep two decimals so 1.0004 does not print as 1."""
    return f"{x:.2f}" if x >= 1 else f"{x:.3g}"


def short(rec_path: Path) -> str:
    return rec_path.stem.split("_eval_")[1]


def comparison_rows(rec: dict, rec_path: Path, top_level: bool) -> list[str]:
    st, out = rec["stats"], []
    link = f"[`module09 eval {short(rec_path)}`](docs/validation-results/{rec_path.name})" if top_level else f"[`{short(rec_path)}`](../../docs/validation-results/{rec_path.name})"
    n_seeds = len(rec["environment"]["seeds"])
    for key, c in st["paired"].items():
        a, b = key.split("->")
        sa, sb = st["per_variant"][a]["success"], st["per_variant"][b]["success"]
        lo, hi = c["token_ratio_sum_ci95"]
        sg = st["seed_sign_test"][key]
        verdict = c["verdict"].replace("more correct (interval above 0)", f"more correct (interval above 0; seed-level sign test {sg['b_better']} / {sg['a_better']} / {sg['tie']}, p {'< 0.001' if sg['p'] < 0.001 else '= ' + format(sg['p'], '.3f')}{', see note 1' if top_level else ''})") \
            if "more correct" in c["verdict"] else c["verdict"].replace("less correct (interval below 0)", f"less correct (interval below 0; seed-level sign test {sg['b_better']} / {sg['a_better']} / {sg['tie']}, p {'< 0.001' if sg['p'] < 0.001 else '= ' + format(sg['p'], '.3f')})")
        cells = [LABEL[key], f"{ksn(sa)} -> {ksn(sb)}", f"{n_seeds} seeds", fmt_p(c["mcnemar_p"]), f"{r3(c['token_ratio_sum'])} ({r3(lo)} to {r3(hi)})", verdict, link]
        out.append(("| 09 | " if top_level else "| ") + " | ".join(cells) + " |")
    return out


def variant_rows(rec: dict) -> list[str]:
    out = []
    for v, x in rec["stats"]["per_variant"].items():
        t = x["tokens"]
        out.append(f"| {BASE[v]} (`{v}`) | {ksn(x['success'])} | {t['median']:,.0f} ({t['p25']:,.0f} to {t['p75']:,.0f}) | {t['min']:,.0f} to {t['max']:,.0f} | {x['errors']} |")
    return out


def kind_rows(rec: dict) -> list[str]:
    vs = list(rec["stats"]["per_variant"])
    out = ["| Question kind | " + " | ".join(BASE[v] for v in vs) + " |", "|---|" + "--:|" * len(vs)]
    for k, d in rec["stats"]["by_kind"].items():
        out.append(f"| `{k}` | " + " | ".join(d[v] for v in vs) + " |")
    return out


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else latest()
    rec = json.loads(path.read_text())
    print("# per variant\n" + "\n".join(["| Variant | Correct, k/n (95% Wilson) | Median tokens (IQR) | Min to max | Errors |", "|---|---|--:|--:|--:|"] + variant_rows(rec)))
    print("\n# by question kind (descriptive, 12 questions per cell)\n" + "\n".join(kind_rows(rec)))
    print("\n# module README comparisons\n" + "\n".join(["| Harness change | Correctness, k/n (95% Wilson) | Units | McNemar p | Tokens: sum ratio (95% CI) | Verdict | Record |", "|---|---|---|--:|---|---|---|"] + comparison_rows(rec, path, False)))
    print("\n# top-level README row (headline comparison)\n" + comparison_rows(rec, path, True)[0])


if __name__ == "__main__":
    main()
