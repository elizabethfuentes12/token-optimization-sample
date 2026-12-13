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


def credentials_message(cfg: dict) -> str:
    """Say what is true for the configured provider. A local model (Ollama, vLLM, llama.cpp) needs no key,
    even if an unrelated OPENAI_API_KEY happens to be set in the shell."""
    from token_lab.llm import PROVIDER_DEFAULTS

    spec = PROVIDER_DEFAULTS.get(cfg.get("provider"))
    if cfg.get("provider") == "bedrock":
        return "uses your AWS credentials (not checked here)"
    if spec is not None and not spec.needs_key:
        return "not needed for this provider (a local server ignores any key)"
    return "an API key is set (value not shown)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="make one small model call")
    args = ap.parse_args()
    ok = True

    ok &= check("Python >= 3.10", lambda: sys.version.split()[0] if sys.version_info >= (3, 10) else (_ for _ in ()).throw(RuntimeError(sys.version)))
    ok &= check("token_lab installed (pip install -e .)", lambda: importlib.import_module("token_lab").__name__)

    def offline_roundtrip():
        from token_lab import HashingEmbedder, PointerStore, count_tokens, counter_name

        assert count_tokens("hello world") >= 1
        assert "pointer" in PointerStore(threshold_chars=5).put("k", {"a": "x" * 50})
        e = HashingEmbedder()
        assert len(e.embed("hi there")) > 0
        return f"token counter = {counter_name()}"

    ok &= check("offline helpers work", offline_roundtrip)
    ok &= check("strands-agents importable (needed for live agent demos)", lambda: importlib.import_module("strands").__name__, required=False)
    ok &= check("mcp importable (module 04)", lambda: importlib.import_module("mcp").__name__, required=False)

    from token_lab import ConfigError, describe, resolve_config
    from token_lab.llm import load_env

    print("\n.env file loaded:", "yes" if load_env() else "no (using shell environment only)")
    print("Model configuration:", describe())
    try:
        cfg = resolve_config()
        print("[ok]   model credentials: " + credentials_message(cfg))
        if cfg["provider"] == "ollama":
            print("       Ollama reminder: its default context is 4096 tokens. Module 01 naive needs 32768: "
                  "start the server with OLLAMA_CONTEXT_LENGTH=32768 (docs/open-models.md).")
    except ConfigError as exc:
        print(f"[warn] model credentials: {exc}")
        print("       The offline half of every module still works. Live parts need a key or a local model.")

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
