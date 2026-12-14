"""Three routers behind one interface: route(text) -> (label, routing_tokens, seconds, extra).

rule    offline stub, standard library only (the fallback)
llm     one forced structured-output call through strands LLMDecisionModel on get_model()
decider the local strands-decider model (optional, large download, needs torch)
"""

from __future__ import annotations

import asyncio
import re
import time

from scenarios import CRITERIA, QUESTION

_MULTI = re.compile(r"\b(compare|then|correlate|analy[sz]e|plan|design|draft|recommend|explain|rank|merge|summari[sz]e|justify|review|propose|decide)\b", re.I)


class RuleRouter:
    name = "rule"
    # The keyword list and the threshold were written while reading the 24 labels in scenarios.py, so its score on
    # them is a fit, not a result. Every output that prints this router's score says so.
    tuned_on_labels = True

    def route(self, text: str):
        t0 = time.perf_counter()
        score = len(_MULTI.findall(text)) + (len(text.split()) > 18)
        return ("large" if score >= 2 else "small"), 0, time.perf_counter() - t0, {}


class LLMRouter:
    """Routing by asking the configured model one closed question (an LLM call per request)."""

    def __init__(self):
        from strands.decisions import LLMDecisionModel
        from token_lab import get_model, resolve_config

        self.name = "llm"
        self.model_id = resolve_config().get("model")
        self._dm = LLMDecisionModel(model=get_model())

    def route(self, text: str):
        from strands.decisions import Uncertain

        # "uncertainty" is ON: the model may answer "uncertain" (a third option, no numeric confidence).
        # An uncertain answer is escalated to "large" here, the safe side, and recorded as uncertain=True.
        q = {"tier": {"question": QUESTION + " small = " + CRITERIA["small"] + "; large = " + CRITERIA["large"],
                      "choices": ["small", "large"], "uncertainty": True}}
        t0 = time.perf_counter()
        res = asyncio.run(self._dm.ask(text, q))
        usage = res.usage
        # None means the backend reported no usage ("not reported"), which is different from 0 tokens.
        tokens = int(usage.get("totalTokens", 0)) if usage else None
        ans = res.answers["tier"]
        uncertain = isinstance(ans, Uncertain)
        pred = "large" if uncertain else str(ans)
        return pred, tokens, time.perf_counter() - t0, {"uncertain": uncertain, "usage": dict(usage) if usage else None}


class DeciderRouter:
    def __init__(self, path_or_repo: str, device: str = "cpu", dtype: str | None = "bfloat16"):
        from strands_decider.core import Request
        from strands_decider.decision import load_decision_engine

        self.name = "decider"
        self._Request = Request
        self.engine = load_decision_engine(path_or_repo, device=device, dtype=dtype)

    def route(self, text: str):
        req = self._Request.model_validate({"state": text, "questions": {"tier": {
            "type": "choice", "instructions": QUESTION, "criteria": CRITERIA}}})
        t0 = time.perf_counter()
        r = self.engine.evaluate(req).model_dump(exclude_none=True)
        dt = time.perf_counter() - t0
        a = r["answers"]["tier"]
        u = r.get("usage", {})
        return a["choice"], u.get("input_tokens", 0) + u.get("output_tokens", 0), dt, {"confidence": a["confidence"], "usage": u}
