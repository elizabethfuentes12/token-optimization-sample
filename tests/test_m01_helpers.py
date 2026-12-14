"""Module 01 offline tests: seeded generator, ground truth, answer checker, offline demo without strands."""

import pathlib
import subprocess
import sys

from token_lab.m01_helpers import answer_correct, generate_log_events, ground_truth

ROOT = pathlib.Path(__file__).resolve().parent.parent
M01 = ROOT / "modules" / "01-context-overflow"


def test_generator_is_deterministic_and_seeded():
    a = generate_log_events("api-gateway", 2, seed=7)
    assert a == generate_log_events("api-gateway", 2, seed=7)
    assert a != generate_log_events("api-gateway", 2, seed=8)
    assert a != generate_log_events("auth", 2, seed=7)
    assert len(a) == 200


def test_trace_only_on_errors_when_requested():
    logs = generate_log_events("x", 1, include_trace=True)
    assert all(("stack_trace" in e) == (e["level"] == "ERROR") for e in logs)
    assert not any("stack_trace" in e for e in generate_log_events("x", 1, include_trace=False))


def test_ground_truth_matches_manual_count():
    logs = generate_log_events("api-gateway", 2, seed=7)
    t = ground_truth(logs)
    assert t["total_errors"] == sum(1 for e in logs if e["level"] == "ERROR")
    assert sum(t["errors_by_service"].values()) == t["total_errors"]
    assert t["top_count"] == max(t["errors_by_service"].values())
    assert all(t["errors_by_service"][s] == t["top_count"] for s in t["top_services"])


def test_answer_checker():
    t = {"total_errors": 54, "top_services": ["db-connector"]}
    assert answer_correct("54 errors; db-connector had the most", t)
    assert not answer_correct("38 errors; db-connector had the most", t)
    assert not answer_correct("154 errors; db-connector", t)
    assert not answer_correct("54 errors; auth-service", t)
    assert answer_correct("1,054 events but 54 errors, db-connector", t)


def test_offline_demo_runs_without_strands():
    """Block strands at import time: the offline demo must need only the standard library + token_lab."""
    code = (
        "import sys; sys.modules['strands'] = None; sys.path.insert(0, %r); import runpy; "
        "runpy.run_path('offline_demo.py', run_name='__main__')" % str(ROOT / "src")
    )
    r = subprocess.run([sys.executable, "-c", code], cwd=M01, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    assert "ERROR events of 200" in r.stdout


def test_selective_summary_solution_matches_ground_truth():
    import importlib.util
    spec = importlib.util.spec_from_file_location("sol01s", ROOT / "solutions" / "01_selective_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    summary, raw_est, sel_est = mod.compare()
    t = ground_truth(generate_log_events("api-gateway", 2))
    assert summary["total_errors"] == t["total_errors"]
    assert list(summary["top_services"])[0] in t["top_services"]
    assert sel_est < raw_est / 10
