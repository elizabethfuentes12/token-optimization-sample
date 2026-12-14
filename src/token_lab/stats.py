"""Statistics for the evaluation standard (docs/evaluation-standard.md). Standard library only.

Every claim in the tutorial is a comparison between harness variants on the SAME inputs. These helpers
turn raw per-trial rows into the numbers the standard asks for: success rates with a 95% Wilson
interval, token medians with spread, paired differences with a bootstrap interval, and a verdict that
says whether the data supports a difference at all.
"""

from __future__ import annotations

import math
import random
import statistics
from collections import defaultdict
from typing import Iterable

Z95 = 1.959963984540054


def wilson(successes: int, n: int, z: float = Z95) -> tuple[float, float]:
    """95% Wilson score interval for a proportion. Stays inside [0, 1] and works at 0/n and n/n."""
    if n <= 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    lo = 0.0 if successes == 0 else max(0.0, centre - half)
    hi = 1.0 if successes == n else min(1.0, centre + half)
    return (lo, hi)


def quantile(values: list[float], q: float) -> float:
    """Linear-interpolation quantile (same as numpy's default) on a non-empty list."""
    xs = sorted(values)
    if not xs:
        raise ValueError("quantile of an empty list")
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def describe_tokens(values: Iterable[float]) -> dict:
    """Median, interquartile range, min, max and mean of a token column (MEASURED values only)."""
    xs = [float(v) for v in values]
    if not xs:
        return {"n": 0}
    return {
        "n": len(xs),
        "median": quantile(xs, 0.5),
        "p25": quantile(xs, 0.25),
        "p75": quantile(xs, 0.75),
        "min": min(xs),
        "max": max(xs),
        "mean": statistics.fmean(xs),
    }


def success_summary(flags: Iterable[bool]) -> dict:
    """Count, rate and Wilson 95% interval of boolean outcomes."""
    fs = [bool(f) for f in flags]
    k, n = sum(fs), len(fs)
    lo, hi = wilson(k, n)
    return {"successes": k, "n": n, "rate": (k / n) if n else None, "ci95": [lo, hi]}


def bootstrap_ci(values: list[float], stat=statistics.fmean, iters: int = 5000, seed: int = 0,
                 alpha: float = 0.05) -> tuple[float, float]:
    """Percentile bootstrap interval of ``stat`` over ``values`` (fixed seed: reproducible)."""
    if not values:
        raise ValueError("bootstrap of an empty list")
    rng = random.Random(seed)
    n = len(values)
    boots = sorted(stat([values[rng.randrange(n)] for _ in range(n)]) for _ in range(iters))
    return (quantile(boots, alpha / 2), quantile(boots, 1 - alpha / 2))


def mcnemar_exact(only_a: int, only_b: int) -> float:
    """Two-sided exact McNemar p-value from the discordant pair counts (binomial test, p = 0.5)."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def _cluster_bootstrap(clusters: list[list], stat, iters: int = 5000, seed: int = 0,
                       alpha: float = 0.05) -> tuple[float, float]:
    """Bootstrap that resamples whole clusters (one cluster = all trials of one seed).

    Repetitions of one seed at temperature 0 are not independent, so resampling single trials makes
    intervals too narrow. Resampling seeds keeps the dependence inside each cluster.
    """
    rng = random.Random(seed)
    m = len(clusters)
    boots = []
    for _ in range(iters):
        sample = [x for _ in range(m) for x in clusters[rng.randrange(m)]]
        boots.append(stat(sample))
    boots.sort()
    return (quantile(boots, alpha / 2), quantile(boots, 1 - alpha / 2))


def paired(rows: list[dict], a: str, b: str, key: tuple[str, ...] = ("seed", "size", "rep"),
           variant_field: str = "variant", success_field: str = "correct",
           tokens_field: str = "total_tokens", cluster_field: str = "seed") -> dict:
    """Compare variant ``b`` against ``a`` on the trials they share (same seed, size and repetition).

    Returns:
    * the paired success table and the exact McNemar p-value on the discordant pairs;
    * the mean paired difference in success with a 95% interval from a CLUSTER bootstrap by seed;
    * the token ratio sum(b) / sum(a) over the shared trials (the primary token metric: it is what a
      budget pays, and it does not hide a cost that lands on a subset of trials), with a cluster
      bootstrap interval; the median per-trial ratio is kept as a secondary description.
    Trials where either variant has no measured tokens are left out of the token part.
    """
    by_key: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for r in rows:
        by_key[tuple(r.get(k) for k in key)][r[variant_field]] = r
    pairs = [(v[a], v[b]) for v in by_key.values() if a in v and b in v]
    if not pairs:
        return {"pairs": 0}
    both = only_a = only_b = neither = 0
    clusters: dict = defaultdict(list)
    for ra, rb in pairs:
        ca, cb = bool(ra.get(success_field)), bool(rb.get(success_field))
        both += ca and cb
        only_a += ca and not cb
        only_b += cb and not ca
        neither += not ca and not cb
        ta, tb = ra.get(tokens_field), rb.get(tokens_field)
        clusters[ra.get(cluster_field)].append(
            (float(cb) - float(ca), ta if (ta and tb) else None, tb if (ta and tb) else None))
    groups = list(clusters.values())

    def diff_stat(xs):
        return statistics.fmean(x[0] for x in xs)

    def sum_ratio(xs):
        ta = sum(x[1] for x in xs if x[1] is not None)
        tb = sum(x[2] for x in xs if x[2] is not None)
        return tb / ta if ta else float("nan")

    flat = [x for g in groups for x in g]
    out = {
        "pairs": len(pairs),
        "clusters": len(groups),
        "success_table": {"both": both, f"only_{a}": only_a, f"only_{b}": only_b, "neither": neither},
        "mcnemar_p": mcnemar_exact(only_a, only_b),
        "success_diff_mean": diff_stat(flat),
        "success_diff_ci95": list(_cluster_bootstrap(groups, diff_stat)),
    }
    tok = [x for x in flat if x[1] is not None]
    if tok:
        tgroups = [[x for x in g if x[1] is not None] for g in groups]
        tgroups = [g for g in tgroups if g]
        out["token_ratio_sum"] = sum_ratio(tok)
        out["token_ratio_sum_ci95"] = list(_cluster_bootstrap(tgroups, sum_ratio))
        out["token_ratio_median"] = quantile([x[2] / x[1] for x in tok], 0.5)
        # Backward-compatible names: the verdict reads the primary metric.
        out["token_ratio_ci95"] = out["token_ratio_sum_ci95"]
    return out


def verdict(cmp: dict) -> str:
    """Plain-language reading of a ``paired`` result, used in READMEs. Conservative on purpose."""
    if not cmp.get("pairs"):
        return "no paired trials"
    parts = []
    lo, hi = cmp["success_diff_ci95"]
    # Both the cluster interval and the exact McNemar test must agree before a correctness claim.
    p_ok = cmp.get("mcnemar_p", 0.0) < 0.05
    if lo > 0 and p_ok:
        parts.append("more correct (interval above 0)")
    elif hi < 0 and p_ok:
        parts.append("less correct (interval below 0)")
    else:
        parts.append("no detectable change in correctness")
    if "token_ratio_ci95" in cmp:
        tlo, thi = cmp["token_ratio_ci95"]
        if thi < 1:
            parts.append("fewer tokens")
        elif tlo > 1:
            parts.append("more tokens")
        else:
            parts.append("no detectable change in tokens")
    return "; ".join(parts)


def summarize(rows: list[dict], variant_field: str = "variant", success_field: str = "correct",
              tokens_field: str = "total_tokens") -> dict:
    """Per-variant success summary and token description."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r[variant_field]].append(r)
    return {
        v: {
            "success": success_summary(r.get(success_field) for r in rs),
            "tokens": describe_tokens(r[tokens_field] for r in rs if r.get(tokens_field)),
            "errors": sum(1 for r in rs if r.get("error")),
        }
        for v, rs in groups.items()
    }
