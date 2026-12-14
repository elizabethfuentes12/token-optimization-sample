"""Net seed-level sign test vs the informational majority version (synthetic data)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from seed_sign_test import sign  # noqa: E402


def _rows(variant, per_seed):
    return [{"variant": variant, "seed": s, "correct": c} for s, trials in enumerate(per_seed) for c in trials]


def test_net_detects_within_seed_gain_that_majority_misses():
    # a is right 2/3 and b right 3/3 on every one of 8 seeds: majority is right for both, so a tie everywhere.
    rows = _rows("a", [[True, True, False]] * 8) + _rows("b", [[True, True, True]] * 8)
    r = sign(rows, "a", "b")
    assert (r["b_better"], r["a_better"], r["tie"]) == (8, 0, 0)
    assert r["p"] < 0.05
    m = r["majority"]
    assert (m["b_better"], m["a_better"], m["tie"]) == (0, 0, 8)
    assert m["p"] == 1.0


def test_both_agree_when_no_gain():
    rows = _rows("a", [[True, False, True]] * 6) + _rows("b", [[True, False, True]] * 6)
    r = sign(rows, "a", "b")
    assert (r["b_better"], r["a_better"], r["tie"]) == (0, 0, 6)
    assert (r["majority"]["b_better"], r["majority"]["a_better"], r["majority"]["tie"]) == (0, 0, 6)
    assert r["p"] == r["majority"]["p"] == 1.0
