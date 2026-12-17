"""Module 02: grading of the FULL tool sequence and the noise floor, with real tool lists from the eval record."""

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "modules" / "02-tool-selection"))

from token_lab.m02_helpers import first_tool_flips, grade_sequence  # noqa: E402

# Real lists from module02_tool-selection_gpt-4o-mini_eval_20261214T003740Z.json
REAL = {
    "clean": (["get_flight_status"], "get_flight_status"),
    "extra_wrong_after_right": (["get_flight_details", "get_flight_status"], "get_flight_details"),  # IB6500 question, variant all
    "multi_intent_both": (["convert_currency", "get_timezone"], ("convert_currency", "get_timezone")),
    "decision_repeats_one_tool": (["translate_phrase"] * 6, "translate_phrase"),
    "wrong_tool_only": (["search_car_rentals"], "book_car_rental"),                                  # Rome car question, variant all
    "no_tool": ([], "get_tipping_customs"),
    "wrong_first_right_second": (["get_flight_status", "get_flight_details"], "get_flight_details"),  # constructed from the two real tools above
}


def test_clean_sequence_is_fully_correct():
    g = grade_sequence(*REAL["clean"])
    assert g == {"first_correct": True, "any_expected_called": True, "any_wrong_called": False, "n_calls": 1}


def test_right_first_then_extra_tool_is_correct_on_first_tool_but_flags_a_wrong_call():
    g = grade_sequence(*REAL["extra_wrong_after_right"])
    assert g["first_correct"] and g["any_expected_called"] and g["any_wrong_called"] and g["n_calls"] == 2


def test_wrong_first_then_right_fails_the_first_tool_metric_only():
    g = grade_sequence(*REAL["wrong_first_right_second"])
    assert not g["first_correct"] and g["any_expected_called"] and g["any_wrong_called"]


def test_wrong_tool_only_and_no_tool():
    g = grade_sequence(*REAL["wrong_tool_only"])
    assert not g["first_correct"] and not g["any_expected_called"] and g["any_wrong_called"]
    g = grade_sequence(*REAL["no_tool"])
    assert g == {"first_correct": False, "any_expected_called": False, "any_wrong_called": False, "n_calls": 0}


def test_multi_intent_and_repeated_calls():
    g = grade_sequence(*REAL["multi_intent_both"])
    assert g["first_correct"] and not g["any_wrong_called"]
    g = grade_sequence(*REAL["decision_repeats_one_tool"])
    assert g["first_correct"] and g["n_calls"] == 6 and not g["any_wrong_called"]


def test_first_tool_flips():
    assert not first_tool_flips([["a"], ["a", "b"]])
    assert first_tool_flips([["a"], ["b"]])
    assert first_tool_flips([[], ["a"]])      # no tool vs a tool is a change
    assert not first_tool_flips([[], []])


def _latest(pattern):
    return sorted(glob.glob(str(ROOT / "docs" / "validation-results" / pattern)))[-1]


def test_latest_record_rows_match_the_helpers_and_carry_the_noise_floor():
    rec = json.loads(Path(_latest("module02_tool-selection_gpt-4o-mini_eval_*.json")).read_text())
    assert rec["complete"] and rec["environment"]["repeats_of_all_33_held_out"] >= 2
    for r in rec["rows"]:
        g = grade_sequence(r["all_tools_called"], r["expected"])
        assert g["first_correct"] == r["correct"]
        assert g["any_expected_called"] == r["any_expected_called"] and g["any_wrong_called"] == r["any_wrong_called"]
    nf = rec["summary"]["noise_floor_held_out"]
    assert nf["questions"] == 41 and nf["first_tool_changed"]["n"] == 41
    runs = {}
    for r in rec["rows"]:
        if r["set"] == "held_out" and (r["variant"] == "all" or r["variant"].startswith("all_repeat")):
            runs.setdefault(r["variant"], {})[r["question"]] = r["all_tools_called"]
    flips = [q for q in runs["all"] if first_tool_flips([x[q] for x in runs.values()])]
    assert len(flips) == nf["first_tool_changed"]["k"]
