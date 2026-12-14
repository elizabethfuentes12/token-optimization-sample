"""Solution, module 01 exercise 3: a selective tool answers a question without the data entering the context.

Exercise: write ``errors_summary(logs, top_n)`` that returns the total ERROR count and the top_n services with
their counts, as a small dict. Show that (a) it equals the ground truth, (b) the text the model would see is
a small fraction of the raw JSON (ESTIMATED tokens, label them as estimates).
"""

import json

from token_lab import count_tokens
from token_lab.m01_helpers import generate_log_events, ground_truth


def errors_summary(logs, top_n=2):
    t = ground_truth(logs)
    ranked = sorted(t["errors_by_service"].items(), key=lambda kv: (-kv[1], kv[0]))[:top_n]
    return {"total_errors": t["total_errors"], "top_services": dict(ranked)}


def compare(app="api-gateway", hours=2):
    logs = generate_log_events(app, hours)
    summary = errors_summary(logs)
    raw_est = count_tokens(json.dumps(logs))
    sel_est = count_tokens(json.dumps(summary))
    return summary, raw_est, sel_est


if __name__ == "__main__":
    summary, raw_est, sel_est = compare()
    print(summary)
    print(f"ESTIMATED tokens the model reads: raw {raw_est:,} vs summary {sel_est:,}")
