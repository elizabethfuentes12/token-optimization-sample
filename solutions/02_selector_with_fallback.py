"""Solution, module 02: do not trust the selector blindly.

If the best similarity is below ``min_score`` the selector is unsure, so send ALL tools (or a larger k).
This trades tokens for recall, which is the right default when a wrong tool is worse than extra tokens.
"""

from token_lab import ToolSelector, cosine


class SafeToolSelector(ToolSelector):
    def select_safe(self, query: str, top_k: int = 3, min_score: float = 0.35, fallback_k: int = 8):
        qv = self.embedder.embed(query)
        scores = [cosine(qv, v) for v in self._vecs]
        best = max(scores)
        k = top_k if best >= min_score else fallback_k
        order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:k]
        return [self.specs[i] for i in order], best
