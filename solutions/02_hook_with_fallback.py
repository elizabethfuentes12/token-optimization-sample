"""Solution, module 02 exercise 3: put the low-score fallback INSIDE the hook.

Exercise: subclass SemanticToolHook so that, when the best similarity is below ``min_score``, the hook offers
``fallback_k`` tools instead of ``top_k``. Check on HELD_OUT_QUESTIONS that recall goes up, and count how many
requests paid for the larger tool list.

The selection logic (``choose``) is pure Python and testable without a model; the hook only applies it.
It adds modules/02-tool-selection to sys.path to import semantic_hook and tools_pool.
"""

import pathlib
import sys

from token_lab import cosine

# semantic_hook and tools_pool live in the module folder
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "modules" / "02-tool-selection"))


def choose(selector, query, top_k=3, min_score=0.35, fallback_k=8):
    """Return (names, best_score, fell_back)."""
    qv = selector.embedder.embed(query)
    scores = [cosine(qv, v) for v in selector._vecs]
    best = max(scores)
    k = top_k if best >= min_score else fallback_k
    order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:k]
    return [selector.specs[i]["function"]["name"] for i in order], best, k != top_k


def make_hook_class():
    from semantic_hook import SemanticToolHook, _swap_registry
    from token_lab.m02_helpers import query_from_messages

    class FallbackToolHook(SemanticToolHook):
        def __init__(self, tools, top_k=3, min_score=0.35, fallback_k=8, embedder=None):
            super().__init__(tools, top_k=top_k, embedder=embedder)
            self.min_score, self.fallback_k = min_score, fallback_k
            self.fallbacks = 0

        def _trim(self, event):
            query = query_from_messages(event.messages or getattr(event.agent, "messages", []))
            if not query:
                return
            names, _, fell_back = choose(self.selector, query, self.top_k, self.min_score, self.fallback_k)
            self.fallbacks += fell_back
            self.last_selected = names
            _swap_registry(event.agent, [self._by_name[n] for n in names])

    return FallbackToolHook


def held_out_report(min_score=0.35):
    from token_lab import HashingEmbedder, ToolSelector
    from token_lab.m02_helpers import expected_set
    from tools_pool import HELD_OUT_QUESTIONS, SPECS

    sel = ToolSelector(SPECS, HashingEmbedder())
    hits = fell = 0
    for q, expected in HELD_OUT_QUESTIONS:
        names, _, fb = choose(sel, q, min_score=min_score)
        hits += bool(set(expected_set(expected)) & set(names))  # any acceptable tool counts
        fell += fb
    return hits, fell, len(HELD_OUT_QUESTIONS)


if __name__ == "__main__":
    for ms in (0.0, 0.3, 0.35, 0.4, 0.5):
        h, f, n = held_out_report(ms)
        print(f"min_score={ms}: held-out recall {h}/{n}, fell back on {f}/{n} requests")
