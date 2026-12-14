"""Solution, module 04 exercise 1: how many check_job_status calls does an agent need?

One call costs one model turn, so this number is a token cost. An agent that thinks for turn_seconds between
calls and polls with wait_seconds w makes poll k at time k*T + (k-1)*w and the call returns the final state
when that time plus w reaches the job duration J. Hence k = ceil(J / (T + w)).
"""

import math


def polls_needed(job_seconds: float, wait_seconds: float, turn_seconds: float) -> int:
    return max(1, math.ceil(job_seconds / (turn_seconds + wait_seconds)))


def smallest_wait_for_one_poll(job_seconds: float, turn_seconds: float, max_wait: int = 10):
    """Smallest wait_seconds (whole seconds, capped by the server at max_wait) that finishes in one poll, or None."""
    for w in range(0, max_wait + 1):
        if polls_needed(job_seconds, w, turn_seconds) == 1:
            return w
    return None
