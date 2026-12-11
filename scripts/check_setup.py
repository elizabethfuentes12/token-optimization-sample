"""Check that your machine is ready for the tutorial.

    python scripts/check_setup.py          # offline checks only
    python scripts/check_setup.py --live   # also make one tiny model call with your configured provider

Exit code 0 means every REQUIRED check passed. Live-model checks are reported separately because the
offline half of every module works without a model.
"""

import argparse
import importlib
import sys


def check(name, fn, required=True):
    try:
        detail = fn()
        print(f"[ok]   {name}" + (f": {detail}" if detail else ""))
        return True
    except Exception as exc:  # report and keep going
        tag = "FAIL" if required else "warn"
        print(f"[{tag}] {name}: {type(exc).__name__}: {exc}")
        return not required


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="make one small model call")
    args = ap.parse_args()
    ok = True

    ok &= check("Python >= 3.10", lambda: sys.version.split()[0] if sys.version_info >= (3, 10) else (_ for _ in ()).throw(RuntimeError(sys.version)))
    ok &= check("token_lab installed (pip install -e .)", lambda: importlib.import_module("token_lab").__name__)

    def offline_roundtrip():
        from token_lab import HashingEmbedder, PointerStore, SemanticCache, count_tokens, counter_name

        assert count_tokens("hello world") >= 1
        assert "pointer" in PointerStore(threshold_chars=5).put("k", {"a": "x" * 50})
        c = SemanticCache(HashingEmbedder(), threshold=0.8)
        c.store("hi there", "x")
        assert c.lookup("hi there")[0] == "x"
        return f"token counter = {counter_name()}"

    ok &= check("offline helpers work", offline_roundtrip)
    ok &= check("strands-agents importable (needed for live agent demos)", lambda: importlib.import_module("strands").__name__, required=False)
    ok &= check("mcp importable (module 04)", lambda: importlib.import_module("mcp").__name__, required=False)

    from token_lab import describe

    print("\nModel configuration:", describe())

    if args.live:
        def live():
            from strands import Agent
            from token_lab import get_model, usage_from_result

            result = Agent(model=get_model(), callback_handler=None)("Reply with exactly: ready")
            return f"reply={str(result).strip()[:40]!r} tokens={usage_from_result(result)['totalTokens']}"

        ok &= check("one live model call", live)
    else:
        print("Skipped live model call (add --live to test your provider).")

    print("\nAll required checks passed." if ok else "\nSome required checks failed.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
