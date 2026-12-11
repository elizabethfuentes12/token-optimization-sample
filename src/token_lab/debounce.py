"""Duplicate tool-call detection, framework-free.

``modules/03-reasoning-loops/hooks.py`` wires the same rule into Strands through
``BeforeToolCallEvent.cancel_tool``. Here it is plain Python, so you can replay a
recorded call sequence and see how many calls (and therefore tokens) a guard saves.
"""

from __future__ import annotations

from collections import deque


class DebounceGuard:
    """Block a call when the same (tool, input) pair already appeared ``max_repeats`` times
    among the last ``window`` calls."""

    def __init__(self, window: int = 3, max_repeats: int = 2):
        self.window = window
        self.max_repeats = max_repeats
        self._recent: deque[tuple[str, str]] = deque(maxlen=window)
        self.blocked = 0
        self.allowed = 0

    def check(self, tool: str, args) -> tuple[bool, str]:
        key = (tool, str(args))
        if list(self._recent).count(key) >= self.max_repeats:
            self.blocked += 1
            return False, f"BLOCKED: duplicate call to {tool} with the same input"
        self._recent.append(key)
        self.allowed += 1
        return True, "ok"


def replay(calls: list[tuple[str, object]], guard: DebounceGuard | None = None) -> dict:
    """Run a recorded sequence of (tool, args) through a guard and report what survived."""
    guard = guard or DebounceGuard()
    for tool, args in calls:
        guard.check(tool, args)
    return {"total": len(calls), "allowed": guard.allowed, "blocked": guard.blocked}
