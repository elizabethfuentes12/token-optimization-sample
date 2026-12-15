"""Native Memory Pointer Pattern in Strands: ContextOffloader and context_manager (ported from stop-wasting-tokens-sample-for-aws).

Runs the same query on the same seeded data four ways and prints MEASURED tokens and correctness:

  1. no context management        (raw JSON enters the context)
  2. ContextOffloader plugin      (deprecated, removed in Strands v2.0.0; large result stored by the plugin,
                                   model sees a preview + a retrieval tool)
  3. context_manager Offload      (its GA replacement: Offload.truncate("tool_results") with the same 800/200
                                   thresholds, archive in LocalFileStorage, retrieve_context tool)
  4. context_manager="auto"       (Strands default tuning: truncation, summarizing, offloading)

Then shows that offloaded data can be read back by reference from a fresh storage object.
Tools: native_tools.fetch_application_logs only (ordinary function, no pointer logic). The selective
count_errors_by_service tool is left out on purpose: with it available the model skips the data and the
offloader is never tested.

    python test_native_pointer.py
"""

import asyncio
import os
import tempfile

os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from dotenv import load_dotenv
from strands import Agent
from strands.context_manager import ContextManager, Offload
from strands.storage import LocalFileStorage
from strands.vended_plugins.context_offloader import ContextOffloader

import native_tools
import variants as V
from token_lab import get_model, usage_from_result
from token_lab.m01_helpers import answer_correct

load_dotenv()


def measure(label, agent):
    resp = agent(V.QUERY)
    u = usage_from_result(resp)
    ok = answer_correct(str(resp), V.truth())
    print(f"\n{label}: {u['totalTokens']:,} tokens (MEASURED), {u['cycles']} cycles, correct={ok}")
    return {"label": label, "tokens": u["totalTokens"], "correct": ok}


if __name__ == "__main__":
    t = V.truth()
    print(f"Ground truth (Python): {t['total_errors']} ERROR events, top {t['top_services']}")
    tools = [native_tools.fetch_application_logs]
    workdir = tempfile.mkdtemp(prefix="m01-native-")
    rows = [
        measure("no management", Agent(model=get_model(), tools=tools)),
        measure("ContextOffloader", Agent(
            model=get_model(), tools=tools,
            plugins=[ContextOffloader(storage=LocalFileStorage(base_dir=workdir), max_result_tokens=800, preview_tokens=200)])),
        measure("context_manager Offload", Agent(
            model=get_model(), tools=tools,
            context_manager=ContextManager(
                strategies=[Offload.truncate("tool_results", {"preview_tokens": 200}).when(block_threshold=800)],
                archive={"storage": LocalFileStorage(base_dir=tempfile.mkdtemp(prefix="m01-archive-"))}))),
        measure('context_manager="auto"', Agent(model=get_model(), tools=tools, context_manager="auto")),
    ]
    print(f"\n{'Strategy':<26}{'Tokens (measured)':>20}{'Correct':>9}")
    for r in rows:
        print(f"{r['label']:<26}{r['tokens']:>20,}{str(r['correct']):>9}")

    async def persistence():
        await LocalFileStorage(base_dir=workdir).write("demo-key", b'[{"id": 1}]')
        return await LocalFileStorage(base_dir=workdir).read("demo-key")

    print("\nRead back by key from a NEW storage object:", asyncio.run(persistence()))
    print("A durable backend (S3Storage) uses the same interface; not run here.")
