import asyncio
import importlib.util
import pathlib

SOL = pathlib.Path(__file__).resolve().parent.parent / "solutions"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SOL / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_polls_needed_matches_the_offline_demo_table():
    f = _load("04_poll_budget").polls_needed
    # offline_demo.py output with job 4 s / fail 2 s / timeout 6 s and a 0.5 s turn
    assert [f(4, w, 0.5) for w in (0, 2, 6)] == [8, 2, 1]
    assert [f(2, w, 0.5) for w in (0, 2, 6)] == [4, 1, 1]
    assert [f(6, w, 0.5) for w in (0, 2, 6)] == [12, 3, 1]


def test_smallest_wait_for_one_poll():
    m = _load("04_poll_budget")
    assert m.smallest_wait_for_one_poll(10, 1.0) == 9
    assert m.smallest_wait_for_one_poll(30, 1.0) is None  # above the server's 10 s cap


def test_timeout_wrapper_returns_a_clear_state():
    w = _load("04_timeout_wrapper").call_with_timeout

    async def never():
        await asyncio.sleep(5)

    async def quick():
        return "SUCCESS"

    assert asyncio.run(w(never(), 0.05)).startswith("TIMED_OUT")
    assert asyncio.run(w(quick(), 1)) == "SUCCESS"
