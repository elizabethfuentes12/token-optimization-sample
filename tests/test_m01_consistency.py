"""token_lab.consistency (determinism measurement, rule 9) and the reported_total heuristic."""

from token_lab.consistency import cell_consistency, consistency_summary
from token_lab.m01_helpers import reported_total


def _rows(variant, outcomes_by_seed):
    return [{"variant": variant, "seed": s, "size": 200, "rep": i + 1, "correct": ok}
            for s, outs in outcomes_by_seed.items() for i, ok in enumerate(outs)]


def test_cell_consistency():
    assert cell_consistency([{"correct": True}] * 5)["all_correct"]
    assert cell_consistency([{"correct": False}] * 5)["all_wrong"]
    mixed = cell_consistency([{"correct": True}] * 4 + [{"correct": False}])
    assert not mixed["consistent"] and not mixed["all_correct"] and mixed["correct_reps"] == 4


def test_consistent_share_with_wilson_interval_over_seeds():
    # variant a: 3 seeds always right, 1 always wrong, 1 mixed -> 4/5 consistent, 3/5 all-correct
    rows = _rows("a", {1: [True] * 5, 2: [True] * 5, 3: [True] * 5, 4: [False] * 5, 5: [True, False, True, True, True]})
    s = consistency_summary(rows, ["a"])["per_variant"]["a"]
    assert s["seeds"] == 5
    assert (s["consistent"]["k"], s["all_correct"]["k"], s["all_wrong"]["k"], s["mixed"]["k"]) == (4, 3, 1, 1)
    lo, hi = s["consistent"]["ci95"]
    assert 0.37 < lo < 0.40 and 0.96 < hi < 0.99  # Wilson 4/5
    assert s["pooled_correct"]["k"] == 19 and s["pooled_correct"]["n"] == 25


def test_seeds_with_fewer_than_five_reps_are_left_out_and_listed():
    rows = _rows("a", {1: [True] * 5, 2: [True] * 3})
    s = consistency_summary(rows, ["a"])["per_variant"]["a"]
    assert s["seeds"] == 1 and s["short_cells"] == [[2, 200]]


def test_distinct_values_and_mcnemar_between_variants():
    rows = _rows("a", {1: [True] * 5, 2: [True] * 5}) + _rows("b", {1: [True] * 5, 2: [True, False, True, True, True]})
    for r in rows:
        r["answer"] = "x" if r["correct"] else "y"
    s = consistency_summary(rows, ["a", "b"], value_of=lambda r: r["answer"])
    assert s["per_variant"]["a"]["distinct_values"]["max"] == 1
    assert s["per_variant"]["b"]["distinct_values"]["max"] == 2
    assert s["comparisons"]["a~b"]["only_a_consistent"] == 1 and s["comparisons"]["a~b"]["mcnemar_p"] == 1.0


def test_reported_total_reads_real_answer_shapes():
    assert reported_total("In the last 2 hours, there were a total of **54 ERROR events** in the logs.") == 54
    assert reported_total("### Total ERROR Events\n- **Count**: 38\n") == 38
    assert reported_total("- **Total ERROR events:** 1,204 and more") == 1204
    assert reported_total("I could not count them.") is None
    # real selective answers: "200 events" is the number of events, not the ERROR total
    assert reported_total("there were a total of **200 events**, out of which **48 were ERROR events**. \n\nThe service") == 48
    assert reported_total("a total of 200 events occurred, of which 57 were ERROR events, resulting in") == 57
    assert reported_total("- **Total ERROR events**: 41\n- The service with the most ERROR events") == 41


def test_single_value_comparison_between_variants():
    a = _rows("a", {s: [True] * 5 for s in range(1, 9)})
    b = _rows("b", {s: [True] * 5 for s in range(1, 9)})
    for r in a:
        r["answer"] = "42"
    for r in b:
        r["answer"] = str(r["rep"])  # five different answers in every seed
    s = consistency_summary(a + b, ["a", "b"], value_of=lambda r: r["answer"])
    sv = s["comparisons"]["a~b"]["single_value"]
    assert sv["only_a"] == 8 and sv["only_b"] == 0 and sv["mcnemar_p"] < 0.01
    assert s["comparisons"]["a~b"]["all_correct"]["mcnemar_p"] == 1.0
    assert s["comparisons"]["a~b"]["mcnemar_p"] == 1.0  # same graded outcome everywhere: no consistency difference
