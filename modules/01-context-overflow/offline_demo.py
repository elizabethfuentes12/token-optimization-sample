"""Part A (no LLM, no API key): what does the Memory Pointer Pattern save?

Uses the same synthetic log generator as the agent demo, then compares the ESTIMATED tokens the model
would see with and without a pointer. Estimates use token_lab.count_tokens (see counter_name()).

    python offline_demo.py
"""

from tools import _generate_log_events
from token_lab import PointerStore, count_tokens, counter_name

print(f"token counter: {counter_name()}\n")
store = PointerStore(threshold_chars=20_000)
print(f"{'hours':>6} {'events':>7} {'raw tokens':>11} {'pointer tokens':>15} {'ratio':>7}")
for hours in (1, 6, 24):
    logs = _generate_log_events("payments", hours)
    s = store.savings(logs)
    print(f"{hours:>6} {len(logs):>7} {s['raw_tokens_est']:>11,} {s['pointer_tokens_est']:>15,} {s['ratio_est']:>6}x")

print("\nWhat the model sees instead of the data:")
print(store.put("logs-payments", _generate_log_events("payments", 24)))
