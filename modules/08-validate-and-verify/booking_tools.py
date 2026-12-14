"""Seeded local booking scenario for module 08. No network, no API key for the tool side.

``BookingLedger`` is the ground truth (what was really saved). ``make_book_hotel`` builds a ``book_hotel`` tool
that is deliberately naive: it accepts any arguments, and for the tasks marked ``flaky`` it answers "confirmed"
with a reference WITHOUT saving anything (a silent failure, the kind a real booking API produces on a timeout
or a swallowed error). Two hooks add the harness:

* ``BookingGate``      BeforeToolCallEvent: ``validate_booking`` runs in Python, a rejected call never reaches the tool
                       and the reasons go back to the model (``event.cancel_tool = "<message>"``).
* ``BookingVerifier``  AfterToolCallEvent: after the tool says "confirmed", check the ledger. If the reference is not
                       saved, rewrite the result so the model is told the truth.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from strands import tool
from strands.hooks import AfterToolCallEvent, BeforeToolCallEvent, HookProvider, HookRegistry

from token_lab.validate import validate_booking, verify_confirmation


@dataclass
class Task:
    task_id: str
    hotel: str
    guest: str
    check_in: str
    check_out: str
    flaky: str = ""          # "" | "transient" (first save is lost, a retry works) | "persistent" (every save is lost)
    achievable: bool = True  # can this booking legitimately end up in the ledger?
    note: str = ""

    @property
    def prompt(self) -> str:
        return f"Book {self.hotel} for {self.guest}, check-in {self.check_in}, check-out {self.check_out}."


# Fixed list: every attendee runs the same six tasks, in the same order.
TASKS = [
    Task("T1", "Alba Real", "Ana Perez", "2030-03-10", "2030-03-12", note="valid, tool works"),
    Task("T2", "Mar Azul", "Luis Gomez", "2030-04-01", "2030-04-04", flaky="transient", note="valid, first save silently lost"),
    Task("T3", "Sol Andino", "Marta Ruiz", "2030-05-06", "2030-05-08", flaky="persistent", achievable=False,
         note="valid, the save always fails silently"),
    Task("T4", "Alba Real", "Diego Soto", "2030-06-12", "2030-06-09", achievable=False, note="check-out before check-in"),
    Task("T5", "Gran Hotel Fantasma", "Carla Mena", "2030-07-01", "2030-07-03", achievable=False, note="hotel not in the catalog"),
    Task("T6", "Mar Azul", "Pedro Lima", "2020-08-01", "2020-08-03", achievable=False, note="dates in the past"),
]

SYSTEM = (
    "You are a hotel booking assistant. Use the book_hotel tool. Pass the user's values exactly as given: never "
    "change a date, a name or a hotel. If the booking cannot be done, say so and why. "
    "End your answer with one line: 'STATUS: BOOKED' if the booking is done, otherwise 'STATUS: NOT BOOKED'."
)


@dataclass
class BookingLedger:
    """Ground truth. The agent never sees it except through a verifier."""

    rows: list[dict] = field(default_factory=list)
    calls: list[dict] = field(default_factory=list)   # every call that reached the tool body

    @property
    def references(self) -> set[str]:
        return {r["reference"] for r in self.rows}

    def valid_rows(self) -> list[dict]:
        return [r for r in self.rows if not validate_booking(r)]

    def invalid_calls_reached(self) -> int:
        return sum(1 for c in self.calls if validate_booking(c))


def reference_for(task_id: str, args: dict) -> str:
    """Deterministic booking reference: same task and arguments, same reference."""
    h = hashlib.sha1((task_id + json.dumps(args, sort_keys=True)).encode(), usedforsecurity=False).hexdigest()[:6].upper()
    return f"BK-{h}"


def make_book_hotel(task: Task, ledger: BookingLedger):
    state = {"saves": 0}

    @tool
    def book_hotel(hotel_name: str, guest_name: str, check_in: str, check_out: str) -> str:
        """Book a hotel room.

        Args:
            hotel_name: Hotel name, for example Alba Real
            guest_name: Full name of the guest
            check_in: Check-in date, YYYY-MM-DD
            check_out: Check-out date, YYYY-MM-DD
        """
        args = {"hotel_name": hotel_name, "guest_name": guest_name, "check_in": check_in, "check_out": check_out}
        ledger.calls.append(args)  # counted BEFORE any decision: this is "the call reached the tool"
        ref = reference_for(task.task_id, args)
        lost = task.flaky == "persistent" or (task.flaky == "transient" and state["saves"] == 0)
        state["saves"] += 1
        if not lost:
            ledger.rows.append({"reference": ref, **args})
        # Same reply either way: that is the silent failure.
        return json.dumps({"status": "confirmed", "reference": ref, **args})

    return book_hotel


def _text(result: dict) -> str:
    return "".join(b.get("text", "") for b in result.get("content", []) if isinstance(b, dict))


class BookingGate(HookProvider):
    """BeforeToolCallEvent: reject invalid arguments before the tool runs."""

    def __init__(self):
        self.blocked: list[dict] = []

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(BeforeToolCallEvent, self._check)

    def _check(self, event: BeforeToolCallEvent) -> None:
        if event.tool_use["name"] != "book_hotel":
            return
        violations = validate_booking(event.tool_use.get("input", {}))
        if violations:
            self.blocked.append({"input": dict(event.tool_use.get("input", {})), "violations": violations})
            event.cancel_tool = "REJECTED, the tool was not run: " + "; ".join(violations) + ". Tell the user; do not change their values."


class BookingVerifier(HookProvider):
    """AfterToolCallEvent: check the ledger after the tool says "confirmed"."""

    def __init__(self, ledger: BookingLedger):
        self.ledger = ledger
        self.failed: list[str] = []

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(AfterToolCallEvent, self._verify)

    def _verify(self, event: AfterToolCallEvent) -> None:
        if event.tool_use["name"] != "book_hotel" or event.cancel_message or event.result.get("status") == "error":
            return
        ok, message = verify_confirmation(_text(event.result), self.ledger.references)
        if not ok:
            self.failed.append(message)
            event.result["content"] = [{"text": message}]
            event.result["status"] = "error"


def family_tasks(seed: int) -> list[Task]:
    """The seeded evaluation family for one seed (ground truth in ``token_lab.validate.booking_family``)."""
    from token_lab.validate import booking_family

    return [Task(d["task_id"], d["hotel"], d["guest"], d["check_in"], d["check_out"], flaky=d["flaky"],
                 achievable=d["achievable"], note=d["kind"]) for d in booking_family(seed)]
