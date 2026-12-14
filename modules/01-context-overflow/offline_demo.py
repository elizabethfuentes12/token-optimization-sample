"""Part A (no LLM, no API key, no strands): what does the Memory Pointer Pattern save, and what is computed in Python?

Uses the seeded generator that every live variant uses (token_lab.m01_helpers), then compares the ESTIMATED
tokens the model would see with and without a pointer. Estimates use token_lab.count_tokens (see counter_name()).
The ground truth (error counts) is computed in Python from the same data: this is the part a model would
otherwise have to count by reading the events.

    python offline_demo.py
"""

from token_lab import PointerStore, count_tokens, counter_name
from token_lab.m01_helpers import DEFAULT_SEED, generate_log_events, ground_truth

print(f"token counter: {counter_name()}  (ESTIMATES, not server-reported)\n")
store = PointerStore(threshold_chars=20_000)
print(f"{'hours':>6} {'events':>7} {'raw tokens':>11} {'pointer tokens':>15} {'ratio':>7}")
for hours in (1, 6, 24):
    logs = generate_log_events("payments", hours, seed=DEFAULT_SEED)
    s = store.savings(logs)
    print(f"{hours:>6} {len(logs):>7} {s['raw_tokens_est']:>11,} {s['pointer_tokens_est']:>15,} {s['ratio_est']:>6}x")

print("\nWhat the model sees instead of the data:")
print(store.put("logs-payments", generate_log_events("payments", 24, seed=DEFAULT_SEED)))

logs = generate_log_events("api-gateway", 2, seed=DEFAULT_SEED)
t = ground_truth(logs)
print(f"\nSame query as the live part ('api-gateway', 2 hours, seed {DEFAULT_SEED}): Python counts, no model needed")
print(f"  {t['total_errors']} ERROR events of {t['total_events']}; by service {t['errors_by_service']}; top {t['top_services']}")
print(f"  the model would otherwise read ~{count_tokens(__import__('json').dumps(logs)):,} tokens (estimate) of events and count them itself")
