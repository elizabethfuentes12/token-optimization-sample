"""Solution, module 03: a hard budget on top of duplicate detection.

DebounceGuard stops repeats. A budget stops "different but endless" calls too. In Strands this logic goes
inside a BeforeToolCallEvent hook (see modules/03-reasoning-loops/hooks.py, class LimitToolCounts).
"""

from token_lab import DebounceGuard


class BudgetedGuard(DebounceGuard):
    def __init__(self, max_calls: int = 8, **kw):
        super().__init__(**kw)
        self.max_calls = max_calls
        self.total = 0

    def check(self, tool, args):
        if self.total >= self.max_calls:
            self.blocked += 1
            return False, f"BLOCKED: call budget of {self.max_calls} reached"
        ok, msg = super().check(tool, args)
        if ok:
            self.total += 1
        return ok, msg
