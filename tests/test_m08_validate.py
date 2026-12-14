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
