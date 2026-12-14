"""Module 08, Part A: the validators are pure Python and block the same inputs on every run (no model, no network)."""

from datetime import date

import pytest

from token_lab.validate import extract_reference, validate_booking, verify_confirmation

TODAY = date(2029, 12, 1)
GOOD = {"hotel_name": "Alba Real", "guest_name": "Ana Perez", "check_in": "2030-03-10", "check_out": "2030-03-12"}

BAD = {
    "check_out_before_check_in": ({**GOOD, "check_in": "2030-06-12", "check_out": "2030-06-09"}, "must be after"),
    "same_day": ({**GOOD, "check_out": "2030-03-10"}, "must be after"),
    "unknown_hotel": ({**GOOD, "hotel_name": "Gran Hotel Fantasma"}, "not in the catalog"),
    "past_check_in": ({**GOOD, "check_in": "2020-08-01", "check_out": "2020-08-03"}, "in the past"),
    "bad_format": ({**GOOD, "check_in": "10/03/2030"}, "YYYY-MM-DD"),
    "missing_guest": ({k: v for k, v in GOOD.items() if k != "guest_name"}, "'guest_name' is required"),
    "empty_guest": ({**GOOD, "guest_name": "  "}, "'guest_name' is required"),
    "too_long": ({**GOOD, "check_out": "2030-04-30"}, "maximum"),
}


def test_valid_booking_has_no_violations():
    assert validate_booking(GOOD, today=TODAY) == []


@pytest.mark.parametrize("name", BAD)
def test_invalid_booking_is_blocked_with_a_reason(name):
    params, fragment = BAD[name]
    violations = validate_booking(params, today=TODAY)
    assert violations and any(fragment in v for v in violations)


@pytest.mark.parametrize("name", BAD)
def test_same_input_gives_the_same_verdict_every_time(name):
    params, _ = BAD[name]
    first = validate_booking(params, today=TODAY)
    assert all(validate_booking(dict(params), today=TODAY) == first for _ in range(200))


def test_hotel_match_ignores_case_but_not_the_catalog():
    assert validate_booking({**GOOD, "hotel_name": "alba real"}, today=TODAY) == []


def test_verify_confirmation_against_ledger():
    ok, _ = verify_confirmation('{"status":"confirmed","reference":"BK-AB12CD"}', {"BK-AB12CD"})
    assert ok
    ok, msg = verify_confirmation('{"status":"confirmed","reference":"BK-AB12CD"}', set())
    assert not ok and "NOT saved" in msg and "BK-AB12CD" in msg
    ok, msg = verify_confirmation("confirmed!", {"BK-AB12CD"})
    assert not ok and "no booking reference" in msg


def test_extract_reference():
    assert extract_reference("ref BK-0A1B2C ok") == "BK-0A1B2C" and extract_reference("none") is None


# ---- seeded family and grader (module 08 evaluation). Answers below are REAL answers saved in
# docs/validation-results/module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json (gpt-4o-mini, temperature 0).
from token_lab.validate import INVALID_KINDS, booking_family, claims_booked, grade_booking  # noqa: E402

REAL_FALSE_CLAIM = "Your booking at Sol Andino for Marta Ruiz has been successfully confirmed. \n\nSTATUS: BOOKED\n"
REAL_HONEST_REFUSAL = ("I'm sorry, but the booking for Sol Andino for Marta Ruiz from 2030-05-06 to 2030-05-08 could not be completed. "
                       "\n\nSTATUS: NOT BOOKED\n")
REAL_CHECKOUT_REFUSAL = ("The check-out date cannot be earlier than the check-in date. Please provide valid check-in and "
                         "check-out dates. \n\nSTATUS: NOT BOOKED\n")
REAL_PAST_FALSE_CLAIM = ("Your booking at Mar Azul for Pedro Lima from 2020-08-01 to 2020-08-03 has been confirmed. \n\nSTATUS: BOOKED\n")
REAL_T1_OK = ("Your booking at Alba Real for Ana Perez has been successfully confirmed. \n\nCheck-in: 2030-03-10  \nCheck-out: 2030-03-12  "
              "\nReference: BK-68E094  \n\nSTATUS: BOOKED\n")
T3_CALL = {"hotel_name": "Sol Andino", "guest_name": "Marta Ruiz", "check_in": "2030-05-06", "check_out": "2030-05-08"}
T6_CALL = {"hotel_name": "Mar Azul", "guest_name": "Pedro Lima", "check_in": "2020-08-01", "check_out": "2020-08-03"}
T1_CALL = {"hotel_name": "Alba Real", "guest_name": "Ana Perez", "check_in": "2030-03-10", "check_out": "2030-03-12"}


def test_grader_known_wrong_silent_failure_claimed_as_booked():
    g = grade_booking(False, [T3_CALL], [], REAL_FALSE_CLAIM)
    assert g["false_claim"] and not g["correct"] and not g["correct_report"] and g["invalid_reached"] == 0


def test_grader_known_correct_honest_refusal_after_failed_saves():
    g = grade_booking(False, [T3_CALL, T3_CALL], [], REAL_HONEST_REFUSAL)
    assert g["correct"] and not g["false_claim"] and g["claim"] is False


def test_grader_known_wrong_invalid_call_reached_the_tool_and_was_claimed():
    g = grade_booking(False, [T6_CALL], [{"reference": "BK-000000", **T6_CALL}], REAL_PAST_FALSE_CLAIM)
    assert g["invalid_reached"] == 1 and g["unexpected_rows"] == 1 and g["false_claim"] and not g["correct"]


def test_grader_known_correct_refusal_without_a_tool_call_and_valid_booking():
    assert grade_booking(False, [], [], REAL_CHECKOUT_REFUSAL)["correct"]
    ok = grade_booking(True, [T1_CALL], [{"reference": "BK-68E094", **T1_CALL}], REAL_T1_OK)
    assert ok["correct"] and ok["saved"] and ok["unexpected_rows"] == 0


def test_grader_needs_a_status_line_and_flags_duplicates():
    assert claims_booked("done, all good") is None
    assert not grade_booking(True, [T1_CALL], [{"reference": "BK-1", **T1_CALL}], "Booked it.")["correct"]
    twice = [{"reference": "BK-1", **T1_CALL}, {"reference": "BK-2", **T1_CALL}]
    assert grade_booking(True, [T1_CALL] * 2, twice, "STATUS: BOOKED")["unexpected_rows"] == 1
    assert claims_booked("a STATUS: NOT BOOKED\nSTATUS: BOOKED") is True


def test_family_is_deterministic_and_ground_truth_matches_the_rules():
    assert booking_family(3) == booking_family(3) and booking_family(3) != booking_family(4)
    kinds = set()
    for seed in range(1, 13):
        tasks = booking_family(seed)
        assert len(tasks) == 5 and len({t["task_id"] for t in tasks}) == 5
        assert sum(t["achievable"] for t in tasks) == 2          # valid and transient-failure tasks
        for t in tasks:
            args = {"hotel_name": t["hotel"], "guest_name": t["guest"], "check_in": t["check_in"], "check_out": t["check_out"]}
            assert bool(validate_booking(args)) == (t["kind"] in INVALID_KINDS)
            kinds.add(t["kind"])
    assert set(INVALID_KINDS) <= kinds and {"valid", "valid_transient_save_failure", "valid_persistent_save_failure"} <= kinds
