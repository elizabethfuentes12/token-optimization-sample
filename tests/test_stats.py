"""Offline checks of the evaluation statistics (token_lab.stats)."""
import math

from token_lab import stats


def test_wilson_known_values():
    lo, hi = stats.wilson(0, 10)
    assert lo == 0.0 and math.isclose(hi, 0.2775, abs_tol=1e-3)
    lo, hi = stats.wilson(10, 10)
    assert math.isclose(lo, 0.7225, abs_tol=1e-3) and hi == 1.0
    lo, hi = stats.wilson(15, 30)
    assert math.isclose(lo, 0.3315, abs_tol=1e-3) and math.isclose(hi, 0.6685, abs_tol=1e-3)


def test_quantile_and_describe():
    d = stats.describe_tokens([1, 2, 3, 4])
    assert d["median"] == 2.5 and d["p25"] == 1.75 and d["p75"] == 3.25 and d["min"] == 1 and d["max"] == 4


def test_paired_detects_a_real_gain_and_saving():
    rows = []
    for seed in range(30):
        rows.append({"variant": "naive", "seed": seed, "size": 1, "rep": 0, "correct": seed % 3 == 0, "total_tokens": 1000})
        rows.append({"variant": "lean", "seed": seed, "size": 1, "rep": 0, "correct": True, "total_tokens": 200})
    cmp = stats.paired(rows, "naive", "lean")
    assert cmp["pairs"] == 30 and cmp["success_table"]["only_lean"] == 20
    assert cmp["success_diff_ci95"][0] > 0 and cmp["token_ratio_ci95"][1] < 1
    assert stats.verdict(cmp) == "more correct (interval above 0); fewer tokens"


def test_paired_says_no_change_when_there_is_none():
    rows = []
    for seed in range(30):
        for v in ("a", "b"):
            rows.append({"variant": v, "seed": seed, "size": 1, "rep": 0, "correct": seed % 2 == 0, "total_tokens": 500})
    v = stats.verdict(stats.paired(rows, "a", "b"))
    assert v == "no detectable change in correctness; no detectable change in tokens"


def test_paired_ignores_unmatched_trials():
    rows = [{"variant": "a", "seed": 1, "size": 1, "rep": 0, "correct": True, "total_tokens": 10},
            {"variant": "b", "seed": 2, "size": 1, "rep": 0, "correct": True, "total_tokens": 10}]
    assert stats.paired(rows, "a", "b") == {"pairs": 0}


def test_mcnemar_exact_values():
    assert stats.mcnemar_exact(0, 0) == 1.0
    assert abs(stats.mcnemar_exact(0, 5) - 0.0625) < 1e-9
    assert stats.mcnemar_exact(0, 20) < 1e-5


def test_cluster_bootstrap_widens_for_repeated_seeds():
    # 3 identical repetitions per seed: trial-level resampling would treat them as 3x the data.
    rows = []
    for seed in range(10):
        for rep in range(3):
            rows.append({"variant": "a", "seed": seed, "size": 1, "rep": rep, "correct": False, "total_tokens": 100})
            rows.append({"variant": "b", "seed": seed, "size": 1, "rep": rep, "correct": seed < 3, "total_tokens": 100})
    cmp = stats.paired(rows, "a", "b")
    assert cmp["clusters"] == 10 and cmp["pairs"] == 30
    # 9 discordant pairs from only 3 seeds: the cluster interval reaches 0 or below.
    assert cmp["success_diff_ci95"][0] <= 0.1


def test_token_ratio_uses_sums_and_does_not_hide_a_tail_cost():
    rows = []
    for seed in range(20):
        rows.append({"variant": "a", "seed": seed, "size": 1, "rep": 0, "correct": True, "total_tokens": 100})
        cost = 1000 if seed < 5 else 100  # a retry on a quarter of the trials
        rows.append({"variant": "b", "seed": seed, "size": 1, "rep": 0, "correct": True, "total_tokens": cost})
    cmp = stats.paired(rows, "a", "b")
    assert cmp["token_ratio_median"] == 1.0
    assert cmp["token_ratio_sum"] > 3 and cmp["token_ratio_sum_ci95"][0] > 1
    assert "more tokens" in stats.verdict(cmp)
