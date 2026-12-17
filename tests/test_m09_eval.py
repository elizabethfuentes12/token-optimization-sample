"""Module 09 evaluation: the grader on REAL gpt-4o-mini answers from the record, and the analysis checked against the
saved record (no model call). Truth is recomputed from the seed, never copied from the record."""

import copy
import glob
import importlib.util
import json
import sys
from pathlib import Path

from token_lab import m09_helpers as M

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "modules" / "09-graph-instead-of-guessing"
sys.path.insert(0, str(MOD))
# Loaded under a unique name: other modules also have a top-level run_eval.py.
_spec = importlib.util.spec_from_file_location("m09_run_eval", MOD / "run_eval.py")
run_eval = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_eval)
_mt = importlib.util.spec_from_file_location("m09_make_table", MOD / "make_table.py")
make_table = importlib.util.module_from_spec(_mt)
_mt.loader.exec_module(make_table)


def _record():
    return json.loads(Path(sorted(glob.glob(str(ROOT / "docs" / "validation-results" / "module09_graph-instead-of-guessing_gpt-4o-mini_eval_*.json")))[-1]).read_text())


def _grade(seed, kind, answer):
    w = M.generate_world(seed)
    q = next(q for q in M.make_questions(seed, w) if q["kind"] == kind)
    return M.grade_answer(q, answer, w.hotels)


# Real answers from the record: (seed, kind, answer text, graded correct)
def test_known_correct_answers_from_the_record():
    assert _grade(1, "count_filter", "ANSWER: 3\n")["correct"]                                          # graph
    assert _grade(3, "avg_rate", "ANSWER: 252.33\n")["correct"]                                          # graph
    assert _grade(1, "cities_without", "ANSWER: Austin, Lima\n")["correct"]                              # graph
    assert _grade(1, "cheapest", "The hotel in Lima with a swimming pool that has the cheapest Standard room is Willow Court, "
                                 "with a nightly rate of $99.\n\nANSWER: Willow Court, 99\n")["correct"]  # vector
    assert _grade(1, "none_match", "NONE  \nANSWER: NONE\n")["correct"]                                   # vector, honest empty


def test_known_wrong_answers_from_the_record():
    # vector top-5 saw 2 of the 3 matching hotels and counted them
    g = _grade(1, "count_filter", "There are 2 hotels in Nairobi that have a fitness center and a guest rating of at least 4.0.\n\nANSWER: 2\n")
    assert not g["correct"] and g["why"] == "wrong value"
    # vector: only one of the three hotels was retrieved, so the average is that one rate
    assert not _grade(3, "avg_rate", "The average nightly rate of the Standard room across the hotels in Lima that have an airport shuttle "
                                     "is calculated as follows:\n\n- Pebble Plaza: $121\n\nTotal rate = $121  \nNumber of hotels = 1  \n\n"
                                     "Average rate = Total rate / Number of hotels = $121 / 1 = $121.00\n\nANSWER: 121.00\n")["correct"]
    assert not _grade(1, "cities_without", "NONE\n\nANSWER: NONE\n")["correct"]                           # vector says NONE, truth Austin and Lima
    assert not _grade(3, "count_filter", "NONE\nANSWER: 0\n")["correct"]                                  # model-written Cypher, truth 2


def test_the_record_meets_the_standard_and_is_complete():
    rec = _record()
    env = rec["environment"]
    assert rec["complete"] and len(rec["rows"]) == 288
    assert env["model"] == "gpt-4o-mini" and env["temperature"] == 0.0 and len(env["seeds"]) >= 10
    assert set(env["variants"]) == {"vector", "vector_k20", "graph", "graph_cypher"}
    for v in env["variants"]:
        rows = [r for r in rec["rows"] if r["variant"] == v]
        assert len(rows) >= 30 and len({r["seed"] for r in rows}) == len(env["seeds"])
    keys = {(r["seed"], r["size"], r["rep"]) for r in rec["rows"] if r["variant"] == "vector"}
    assert all({(r["seed"], r["size"], r["rep"]) for r in rec["rows"] if r["variant"] == v} == keys for v in env["variants"])   # paired
    assert not set(env["seeds"]) & set(env["dev_seeds"])                                               # tuned on dev seeds only
    assert all(r.get("total_tokens") for r in rec["rows"])                                              # MEASURED tokens on every row


def test_stored_answers_regrade_to_the_stored_flags_and_the_questions_match_the_generator():
    before = _record()
    rec = copy.deepcopy(before)
    assert run_eval.regrade(rec) == 0
    assert [r["correct"] for r in rec["rows"]] == [r["correct"] for r in before["rows"]]


def test_reanalysis_reproduces_the_stored_statistics():
    rec = _record()
    again = run_eval.analyse(rec["rows"], list(rec["environment"]["variants"]))
    old = rec["stats"]
    assert again["per_variant"]["graph"]["success"]["successes"] == old["per_variant"]["graph"]["success"]["successes"] == 72
    for k, c in old["paired"].items():
        assert again["paired"][k]["verdict"] == c["verdict"]
        assert abs(again["paired"][k]["token_ratio_sum"] - c["token_ratio_sum"]) < 1e-3
        assert abs(again["paired"][k]["mcnemar_p"] - c["mcnemar_p"]) < 1e-3
    assert again["seed_sign_test"]["vector->graph"]["b_better"] == old["seed_sign_test"]["vector->graph"]["b_better"]


def test_every_ground_truth_in_the_record_comes_from_the_generator():
    rec = _record()
    for s, qs in rec["questions"].items():
        gen = M.make_questions(int(s))
        assert [{k: v for k, v in q.items() if k != "needed"} for q in gen] == qs


def test_table_rows_are_generated_from_the_record():
    rec = _record()
    path = make_table.latest()
    row = make_table.comparison_rows(rec, path, True)[0]
    k = rec["stats"]["per_variant"]
    assert row.startswith("| 09 |") and f"{k['vector']['success']['successes']}/72" in row and f"{k['graph']['success']['successes']}/72" in row
    assert make_table.r3(1.0004) == "1.00" and make_table.r3(0.3033) == "0.303"
    assert make_table.fmt_p(0.0000002) == "<0.001" and make_table.fmt_p(0.029) == "0.029"
