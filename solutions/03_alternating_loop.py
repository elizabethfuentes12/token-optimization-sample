"""Solution, module 03 exercise 1: a window that catches an alternating loop.

The live run showed an agent alternating search_flights and check_hotel_price with identical arguments.
DebounceGuard(window=3, max_repeats=2) never blocks it: inside the last 3 allowed calls, any one call
appears at most once. A window of 2 * max_repeats is enough for a loop that alternates between two calls.
"""

from token_lab import DebounceGuard, replay

FLIGHT = ("search_flights", {"origin": "NYC", "destination": "Paris", "max_price": 400})
HOTEL = ("check_hotel_price", {"hotel": "Paris Hotel", "check_in": "2024-03-15"})
ALTERNATING = [FLIGHT, HOTEL] * 4  # 8 calls, the shape of the measured loop


def blocked_for(window: int, max_repeats: int = 2, trace=ALTERNATING) -> int:
    return replay(trace, DebounceGuard(window, max_repeats))["blocked"]


def smallest_window(max_repeats: int = 2, trace=ALTERNATING, limit: int = 12):
    """Smallest window that blocks at least one call of the trace, or None."""
    for w in range(1, limit + 1):
        if blocked_for(w, max_repeats, trace) > 0:
            return w
    return None
