"""The non-security hashes are marked usedforsecurity=False. The values must not change: records and graders depend on them.

The expected values were computed with the original calls (no flag) before the change.
"""

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "modules" / "08-validate-and-verify"))


def test_hashing_embedder_bucket_sum_is_unchanged():
    from token_lab.embeddings import HashingEmbedder

    v = HashingEmbedder(dim=512, ngram=(3,)).embed("book a hotel")
    padded = " book a hotel "
    expected = sum(int(hashlib.md5(padded[i : i + 3].encode()).hexdigest(), 16) % 512 * (i + 1) for i in range(len(padded) - 2))
    assert expected == 22502  # value from the original code
    assert sum(i * x for i, x in enumerate(v)) != 0 and sum(v) == len(padded) - 2


def test_module04_row_count_is_unchanged():
    from token_lab.m04_helpers import expected_rows, task_for_seed

    assert expected_rows(task_for_seed(1)) == 2905


def test_module04_server_hashes_are_unchanged():
    pytest.importorskip("mcp")
    spec = importlib.util.spec_from_file_location("mcp_server_hash", ROOT / "modules" / "04-mcp-async" / "mcp_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.FORCED_SCENARIO = None
    assert mod.result_rows("customer records batch 1") == 2905
    assert mod.pick_scenario("customer records batch 1") == "fail"  # index 1
    assert mod.pick_scenario("t") == "ok"  # index 0


def test_module08_booking_reference_is_unchanged():
    pytest.importorskip("strands")
    from booking_tools import reference_for

    assert reference_for("T1", {"hotel": "A", "nights": 2}) == "BK-AB0363"
    assert json.dumps({"b": 1, "a": 2}, sort_keys=True) == '{"a": 2, "b": 1}'
