"""Solution, module 01: find the payload size where a pointer starts to pay off.

Exercise: for payloads from 5 to 800 log events, print estimated tokens with and without a pointer, and
the smallest size where the pointer is cheaper.
"""

from token_lab import PointerStore, count_tokens


def make_payload(n):
    return [{"i": i, "level": "ERROR" if i % 7 == 0 else "INFO", "msg": f"event {i} from service-{i % 4}"} for i in range(n)]


def break_even(sizes=(5, 10, 20, 50, 100, 200, 400, 800)):
    store = PointerStore(threshold_chars=0)  # always use a pointer so we can compare
    rows = []
    for n in sizes:
        s = store.savings(make_payload(n))
        rows.append((n, s["raw_tokens_est"], s["pointer_tokens_est"]))
    first = next((n for n, raw, ptr in rows if ptr < raw), None)
    return rows, first


if __name__ == "__main__":
    rows, first = break_even()
    for n, raw, ptr in rows:
        print(f"{n:>5} events: raw={raw:>6}  pointer={ptr:>4}")
    print("pointer is cheaper from", first, "events")
