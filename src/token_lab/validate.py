"""Pure-Python validators for the validate-and-verify harness (module 08). Standard library only.

Two checks, both deterministic: the same input gives the same answer on every run, with no model call.

* ``validate_booking``  BEFORE a tool runs: are the arguments allowed? Returns a list of violations.
* ``verify_confirmation``  AFTER a tool runs: does the tool's "confirmed" match what was really saved?

Pattern sources (the owner's earlier repositories, see modules/08-validate-and-verify/README.md):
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
