"""Solution, module 08 exercise: let the harness retry a booking that was not saved, instead of asking the model to.

`BookingVerifier` (modules/08-validate-and-verify/booking_tools.py) only TELLS the model the save failed and hopes it
retries. Here the hook sets ``event.retry = True`` on AfterToolCallEvent, so Strands runs the tool again without
another model call, at most ``max_retries`` times. The retry count is a plain integer in Python, so it is bounded
on every run. If the ledger still does not hold the reference after the last retry, the model is told the truth.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "modules" / "08-validate-and-verify"))

from strands.hooks import AfterToolCallEvent, HookProvider, HookRegistry  # noqa: E402

from booking_tools import _text  # noqa: E402
from token_lab.validate import verify_confirmation  # noqa: E402


class BoundedRetryVerifier(HookProvider):
    def __init__(self, ledger, max_retries: int = 1):
        self.ledger, self.max_retries = ledger, max_retries
        self.retries = 0
        self.failed: list[str] = []

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(AfterToolCallEvent, self._verify)

    def _verify(self, event: AfterToolCallEvent) -> None:
        if event.tool_use["name"] != "book_hotel" or event.cancel_message or event.result.get("status") == "error":
            return
        ok, message = verify_confirmation(_text(event.result), self.ledger.references)
        if ok:
            return
        if self.retries < self.max_retries:
            self.retries += 1
            event.retry = True  # run the tool again, no model call in between
            return
        self.failed.append(message)
        event.result["content"] = [{"text": message}]
        event.result["status"] = "error"
