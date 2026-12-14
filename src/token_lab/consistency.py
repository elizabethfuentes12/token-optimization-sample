"""Determinism measurement (docs/evaluation-standard.md, rule 9). Standard library only.

A claim that a harness makes answers more deterministic needs repeated runs of the SAME input at a
temperature above 0. The unit is the seed (one generated input); its repetitions are the measurement.
For each variant this reports the share of seeds whose graded outcome is identical in every repetition
(with a Wilson interval over seeds), the share of seeds right in every repetition, and how many distinct
values the answers reported (for example the ERROR total, or the offer id).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Callable, Hashable, Iterable

from token_lab.stats import mcnemar_exact, wilson

CELL_FIELDS = ("seed", "size")


def _cells(rows: list[dict], variant: str, cell_fields: tuple, variant_field: str) -> dict[tuple, list[dict]]:
    out: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        if r.get(variant_field) == variant:
            out[tuple(r.get(f) for f in cell_fields)].append(r)
    return out


def _share(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": (k / n) if n else None, "ci95": [lo, hi]}


def cell_consistency(reps: list[dict], outcome_field: str = "correct",
                     value_of: Callable[[dict], Hashable] | None = None) -> dict:
    """One seed: were all repetitions graded the same, and were they all right / all wrong?"""
    outcomes = [bool(r.get(outcome_field)) for r in reps]
    out = {
        "reps": len(reps),
        "correct_reps": sum(outcomes),
        "consistent": len(set(outcomes)) == 1,
        "all_correct": all(outcomes),
        "all_wrong": not any(outcomes),
    }
    if value_of is not None:
        vals = [value_of(r) for r in reps]
        out["values"] = [None if v is None else v for v in vals]
        out["distinct_values"] = len(set(vals))
    return out


def consistency_summary(rows: list[dict], variants: Iterable[str], min_reps: int = 5,
                        cell_fields: tuple = CELL_FIELDS, variant_field: str = "variant",
                        outcome_field: str = "correct",
                        value_of: Callable[[dict], Hashable] | None = None) -> dict:
    """Per variant: consistency over seeds, plus McNemar-exact comparisons of the per-seed
    consistency flags between variants that share seeds. Seeds with fewer than ``min_reps``
    repetitions are listed in ``short_cells`` and left out of the shares (rule 9 asks for >= 5)."""
    variants = list(variants)
    per_variant: dict[str, dict] = {}
    flags: dict[str, dict[tuple, bool]] = {}
    one_value: dict[str, dict[tuple, bool]] = {}
    all_ok: dict[str, dict[tuple, bool]] = {}
    for v in variants:
        cells = _cells(rows, v, cell_fields, variant_field)
        full = {c: cell_consistency(rs, outcome_field, value_of) for c, rs in cells.items() if len(rs) >= min_reps}
        short = [list(c) for c, rs in cells.items() if len(rs) < min_reps]
        n = len(full)
        flags[v] = {c: x["consistent"] for c, x in full.items()}
        all_ok[v] = {c: x["all_correct"] for c, x in full.items()}
        one_value[v] = {c: x["distinct_values"] == 1 for c, x in full.items()} if value_of is not None else {}
        total_reps = sum(x["reps"] for x in full.values())
        entry = {
            "seeds": n,
            "reps_per_seed_min": min((x["reps"] for x in full.values()), default=0),
            "consistent": _share(sum(x["consistent"] for x in full.values()), n),
            "all_correct": _share(sum(x["all_correct"] for x in full.values()), n),
            "all_wrong": _share(sum(x["all_wrong"] for x in full.values()), n),
            "mixed": _share(sum(not x["consistent"] for x in full.values()), n),
            "pooled_correct": _share(sum(x["correct_reps"] for x in full.values()), total_reps),
            "short_cells": short,
            "by_seed": {"|".join(map(str, c)): x for c, x in sorted(full.items(), key=lambda kv: str(kv[0]))},
        }
        if value_of is not None and n:
            d = [x["distinct_values"] for x in full.values()]
            entry["distinct_values"] = {
                "mean_per_seed": sum(d) / n, "max": max(d),
                "seeds_with_one_value": _share(sum(1 for x in d if x == 1), n),
            }
        per_variant[v] = entry
    comparisons = {}
    for i, a in enumerate(variants):
        for b in variants[i + 1:]:
            shared = set(flags[a]) & set(flags[b])
            if not shared:
                continue
            only_a = sum(flags[a][c] and not flags[b][c] for c in shared)
            only_b = sum(flags[b][c] and not flags[a][c] for c in shared)
            comparisons[f"{a}~{b}"] = {
                "seeds": len(shared), f"only_{a}_consistent": only_a, f"only_{b}_consistent": only_b,
                "both_consistent": sum(flags[a][c] and flags[b][c] for c in shared),
                "mcnemar_p": mcnemar_exact(only_a, only_b),
            }
            ua = sum(all_ok[a][c] and not all_ok[b][c] for c in shared)
            ub = sum(all_ok[b][c] and not all_ok[a][c] for c in shared)
            comparisons[f"{a}~{b}"]["all_correct"] = {
                f"only_{a}": ua, f"only_{b}": ub, "both": sum(all_ok[a][c] and all_ok[b][c] for c in shared),
                "mcnemar_p": mcnemar_exact(ua, ub)}
            if value_of is not None:  # same test on "every repetition reported the same value"
                oa = sum(one_value[a][c] and not one_value[b][c] for c in shared)
                ob = sum(one_value[b][c] and not one_value[a][c] for c in shared)
                comparisons[f"{a}~{b}"]["single_value"] = {
                    f"only_{a}": oa, f"only_{b}": ob,
                    "both": sum(one_value[a][c] and one_value[b][c] for c in shared),
                    "mcnemar_p": mcnemar_exact(oa, ob),
                }
    return {"per_variant": per_variant, "comparisons": comparisons, "min_reps": min_reps}
