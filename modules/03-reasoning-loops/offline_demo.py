"""Part A (no LLM, no API key): replay a looping tool-call trace through a guard.

The trace below is SYNTHETIC: it mimics what an agent does when a tool says "More results may be
available" (ambiguous feedback). It is a simulation to teach the guard, not a measurement of any model.
The measured version with a real model is in test_reasoning_loops.ipynb.

    python offline_demo.py
"""

from token_lab import DebounceGuard, replay

LOOPING_TRACE = (
    [("search_flights", {"origin": "NYC", "destination": "Paris", "max_price": 400})] * 6
    + [("check_hotel_price", {"hotel": "Grand", "check_in": "2030-05-01"})] * 5
    + [("book_flight", {"flight": "AirLine A"})]
)

print("no guard      :", {"total": len(LOOPING_TRACE), "allowed": len(LOOPING_TRACE), "blocked": 0})
for window, repeats in ((3, 2), (5, 2), (3, 1)):
    print(f"window={window} max_repeats={repeats}:", replay(LOOPING_TRACE, DebounceGuard(window, repeats)))

# The loop measured in the notebook alternates between two calls. A window of 3 never sees a repeat.
ALTERNATING = [("search_flights", {"destination": "Paris"}), ("check_hotel_price", {"hotel": "Paris Hotel"})] * 4
print()
for window in (3, 4, 6):
    print(f"alternating trace, window={window} max_repeats=2:", replay(ALTERNATING, DebounceGuard(window, 2)))
