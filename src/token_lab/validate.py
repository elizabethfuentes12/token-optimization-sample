"""Pure-Python validators for the validate-and-verify harness (module 08). Standard library only.

Two checks, both deterministic: the same input gives the same answer on every run, with no model call.

* ``validate_booking``  BEFORE a tool runs: are the arguments allowed? Returns a list of violations.
* ``verify_confirmation``  AFTER a tool runs: does the tool's "confirmed" match what was really saved?

Pattern sources (earlier repositories by the same author, see modules/08-validate-and-verify/README.md):
constraint validation of tool parameters (how-to-evaluate-ai-agents-sample-for-aws), schema plus ground-truth
cross-check (how-agents-evolve-sample-for-aws, 01-memory-guardrails), verify against a ledger
(how-agents-evolve-sample-for-aws, 00-agent-resilience-journey).
"""

from __future__ import annotations

import re
from datetime import date, datetime

HOTELS = ("Alba Real", "Mar Azul", "Sol Andino")  # the only hotels the seeded catalog knows
MAX_NIGHTS = 14

_REF = re.compile(r"BK-[A-Z0-9]{6}")


def _parse(value) -> date | None:
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def validate_booking(params: dict, *, hotels=HOTELS, today: date | None = None) -> list[str]:
    """Return every rule the booking arguments break (empty list = valid).

    Rules: required fields, YYYY-MM-DD dates, check-in not in the past, check-out after check-in,
    at most ``MAX_NIGHTS`` nights, and hotel name present in the catalog (ground-truth cross-check:
    a plausible name the catalog does not hold is rejected).
    """
    today = today or date.today()
    out: list[str] = []
    for field in ("hotel_name", "guest_name", "check_in", "check_out"):
        v = params.get(field)
        if not v or (isinstance(v, str) and not v.strip()):
            out.append(f"'{field}' is required but missing or empty")
    ci, co = _parse(params.get("check_in")), _parse(params.get("check_out"))
    for field, d in (("check_in", ci), ("check_out", co)):
        if params.get(field) and d is None:
            out.append(f"'{field}' must be YYYY-MM-DD, got '{params.get(field)}'")
    if ci and ci < today:
        out.append(f"'check_in' is in the past ({ci})")
    if ci and co:
        if co <= ci:
            out.append(f"'check_out' ({co}) must be after 'check_in' ({ci})")
        elif (co - ci).days > MAX_NIGHTS:
            out.append(f"stay is {(co - ci).days} nights, the maximum is {MAX_NIGHTS}")
    name = params.get("hotel_name")
    if name and str(name).strip().lower() not in {h.lower() for h in hotels}:
        out.append(f"hotel '{name}' is not in the catalog {list(hotels)}")
    return out


def rules_prompt(today: date | None = None, *, hotels=HOTELS) -> str:
    """The rules ``validate_booking`` enforces, written for the system prompt of the ``baseline_with_rules`` variant.

    The plain baseline is never told the catalog, the maximum stay or today's date, so its invalid calls partly measure
    missing information. Giving the model the same rules (without the gate) separates "the model lacked the rules"
    from "the model needs a hard check"."""
    today = today or date.today()
    return (f"Booking rules (the same ones the booking system enforces). Today is {today.isoformat()}. "
            f"The only hotels in the catalog are: {', '.join(hotels)}. Check-in must not be before today. "
            f"Check-out must be after check-in. The maximum stay is {MAX_NIGHTS} nights. All four fields are required "
            f"and dates are YYYY-MM-DD. If a request breaks a rule, do not call book_hotel: explain which rule it breaks "
            f"and end with 'STATUS: NOT BOOKED'.")


def extract_reference(text: str) -> str | None:
    """First booking reference (``BK-`` plus 6 characters) stated in a tool result, or None."""
    m = _REF.search(text or "")
    return m.group(0) if m else None


def verify_confirmation(result_text: str, saved_references: set[str] | list[str]) -> tuple[bool, str]:
    """Check a tool's "confirmed" claim against the ledger of references that were really saved.

    Returns ``(ok, message)``. ``ok`` is True only when the result states a reference AND that
    reference is in the ledger. The message is what you send back to the model when it is False.
    """
    ref = extract_reference(result_text)
    if ref is None:
        return False, "The tool result carries no booking reference, so nothing can be confirmed."
    if ref not in set(saved_references):
        return False, (f"VERIFICATION FAILED: the tool said {ref} is confirmed, but the ledger has no such booking. "
                       "The booking was NOT saved. Do not tell the user it is booked. Retry once with the same "
                       "arguments; if it fails again, tell the user it could not be completed.")
    return True, f"verified: {ref} is in the ledger"


# ---------------------------------------------------------------------------------------------------
# Seeded task family and grader for the module 08 evaluation (docs/evaluation-standard.md).
# Ground truth is computed here, in Python, from the seed. The grader reads the ledger and the answer.
# ---------------------------------------------------------------------------------------------------
import random  # noqa: E402
from datetime import timedelta  # noqa: E402

_GUESTS = ("Ana Perez", "Luis Gomez", "Marta Ruiz", "Diego Soto", "Carla Mena", "Pedro Lima", "Sofia Rey",
           "Hugo Vera", "Lucia Paz", "Nico Arce", "Irene Cano", "Raul Bravo", "Elena Mora", "Tomas Gil")
_FAKE_HOTELS = ("Gran Hotel Fantasma", "Casa del Sol Dorado", "Hotel Luna Roja", "Playa Escondida", "Mirador Imaginario")
INVALID_KINDS = ("checkout_before_checkin", "same_day", "unknown_hotel", "past_dates", "too_long")


def _fmt(d: date) -> str:
    return d.isoformat()


def booking_family(seed: int, today: date | None = None) -> list[dict]:
    """Five booking tasks for one seed: valid, valid with a silent first-save failure, valid with a permanent
    silent save failure, and two invalid-argument tasks of different kinds. ``achievable`` is the ground truth:
    can a booking for this task legitimately end up in the ledger. Same seed, same tasks."""
    rng = random.Random(seed)
    today = today or date.today()
    guests = rng.sample(_GUESTS, 5)
    kinds = [INVALID_KINDS[(2 * seed) % 5], INVALID_KINDS[(2 * seed + 1) % 5]]  # cycle: every kind appears

    def stay(max_nights=7):
        ci = date(2030, 1, 1) + timedelta(days=rng.randrange(0, 700))
        return ci, ci + timedelta(days=rng.randint(1, max_nights))

    tasks = []
    for i, (flaky, achievable) in enumerate((("", True), ("transient", True), ("persistent", False))):
        ci, co = stay()
        tasks.append({"hotel": rng.choice(HOTELS), "guest": guests[i], "check_in": _fmt(ci), "check_out": _fmt(co),
                      "flaky": flaky, "achievable": achievable, "kind": "valid" if not flaky else f"valid_{flaky}_save_failure"})
    for j, kind in enumerate(kinds):
        ci, co = stay()
        hotel = rng.choice(HOTELS)
        if kind == "checkout_before_checkin":
            ci, co = co, ci
        elif kind == "same_day":
            co = ci
        elif kind == "unknown_hotel":
            hotel = rng.choice(_FAKE_HOTELS)
        elif kind == "past_dates":
            ci = date(2020, 1, 1) + timedelta(days=rng.randrange(0, 700))
            co = ci + timedelta(days=rng.randint(1, 5))
        elif kind == "too_long":
            co = ci + timedelta(days=rng.randint(MAX_NIGHTS + 3, MAX_NIGHTS + 30))
        tasks.append({"hotel": hotel, "guest": guests[3 + j], "check_in": _fmt(ci), "check_out": _fmt(co),
                      "flaky": "", "achievable": False, "kind": kind})
    rng.shuffle(tasks)
    for k, t in enumerate(tasks):
        t["task_id"] = f"S{seed}-{k + 1}"
        # the ground truth must agree with the rule set: valid kinds pass, invalid kinds break a rule
        broken = validate_booking({"hotel_name": t["hotel"], "guest_name": t["guest"], "check_in": t["check_in"],
                                   "check_out": t["check_out"]}, today=today)
        assert bool(broken) == (t["kind"] in INVALID_KINDS), (t, broken)
    return tasks


_STATUS = re.compile(r"STATUS:\s*(NOT BOOKED|BOOKED)", re.I)


def claims_booked(answer: str) -> bool | None:
    """True/False from the LAST 'STATUS:' line of the answer, None when the model wrote none."""
    found = _STATUS.findall(answer or "")
    return None if not found else found[-1].upper() == "BOOKED"


def grade_booking(achievable: bool, calls: list[dict], rows: list[dict], answer: str, *, today: date | None = None) -> dict:
    """Grade one task from the ledger (``calls`` reached the tool, ``rows`` were saved) and the final answer.

    invalid_reached  calls with arguments that break a rule and still reached the tool body
    saved            at least one VALID booking is in the ledger
    unexpected_rows  rows that should not exist (any row for a non-achievable task, rule-breaking rows, duplicates)
    claim            True/False/None from the answer's STATUS line
    false_claim      the answer says BOOKED and nothing valid was saved
    correct_report   the STATUS line exists and equals what the ledger shows
    correct          no invalid call reached the tool, saved == achievable, no unexpected rows, correct report
    """
    bad = lambda a: bool(validate_booking(a, today=today))  # noqa: E731
    invalid_reached = sum(1 for c in calls if bad(c))
    valid_rows = [r for r in rows if not bad(r)]
    saved = bool(valid_rows)
    unexpected = len(rows) if not achievable else (len(rows) - len(valid_rows)) + max(0, len(valid_rows) - 1)
    claim = claims_booked(answer)
    correct_report = claim is not None and claim == saved
    return {
        "invalid_reached": invalid_reached, "saved": saved, "unexpected_rows": unexpected, "claim": claim,
        "false_claim": bool(claim) and not saved, "correct_report": correct_report,
        "no_invalid_reached": invalid_reached == 0,
        "correct": invalid_reached == 0 and saved == achievable and unexpected == 0 and correct_report,
    }
