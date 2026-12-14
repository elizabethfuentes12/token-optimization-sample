"""The harness form of module 02: tools are filtered by a HOOK, on a long-lived agent.

Adapted from SemanticToolHook in why-agents-fail-sample-for-amazon-agentcore (02-semantic-tools-demo/semantic_tools.py).
That version used Amazon Bedrock embeddings, FAISS and Neo4j. This one uses token_lab's embedder (offline
HashingEmbedder by default) and needs no AWS and no database.

How it works (Strands 1.69):
  * the agent is created ONCE with all 33 tools and keeps its conversation across requests
  * on every BeforeInvocationEvent the hook reads the new user message, ranks the tools, and rewrites the
    agent's tool registry so only the selected ones are sent to the model for this request
  * the next request starts from the FULL list again (the hook keeps its own copy of every tool)

Two hooks share that shape:
  SemanticToolHook      top-k by embedding similarity (pure Python, no model call)
  LLMDecisionToolHook   a typed decision (strands.decisions.LLMDecisionModel) picks ONE tool: a model call per request
"""

import asyncio
import concurrent.futures

from strands import tool
from strands.hooks import BeforeInvocationEvent, BeforeToolCallEvent, HookProvider, HookRegistry

from token_lab import HashingEmbedder, ToolSelector, tool_spec
from token_lab.m02_helpers import query_from_messages, select_with_fallback, top_names
from tools_pool import EXTRA_TOOL_DESCRIPTIONS


def make_tools() -> list:
    """The 33 pool tools as Strands tools. Each returns a short synthetic result: this module is about SELECTION.

    The result says it is complete. An earlier stub returned only "(name) ok", and gpt-4o-mini called
    convert_currency 8 times in a row on one question because the result carried no value."""
    tools = []
    for name, desc in EXTRA_TOOL_DESCRIPTIONS.items():
        def make(name=name, desc=desc):
            @tool(name=name, description=desc)
            def f(query: str = "") -> str:
                """Travel tool.

                Args:
                    query: request details
                """
                return f"{name} result for '{query}': [synthetic demo data]. This is the complete result."
            return f
        tools.append(make())
    return tools


def _swap_registry(agent, selected_tools) -> None:
    """Replace the agent's tools for THIS request. Uses the public ToolRegistry.remove / register_tool."""
    reg = agent.tool_registry
    for name in list(reg.registry):
        reg.remove(name)
    for t in selected_tools:
        reg.register_tool(t)


class ToolCallCap(HookProvider):
    """Safety net used by EVERY variant of the comparison: at most ``max_calls`` tool calls per request.

    Without it a request can loop (it did once, on a stub that returned no value). ``fired`` counts the
    cancelled calls of the current request so the record can show when the cap, not the model, ended a request."""

    def __init__(self, max_calls: int = 5):
        self.max_calls = max_calls
        self.calls = 0
        self.fired = 0

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(BeforeInvocationEvent, self._reset)
        registry.add_callback(BeforeToolCallEvent, self._check)

    def _reset(self, event: BeforeInvocationEvent) -> None:
        self.calls = self.fired = 0

    def _check(self, event: BeforeToolCallEvent) -> None:
        self.calls += 1
        if self.calls > self.max_calls:
            self.fired += 1
            event.cancel_tool = "Tool call limit reached for this request. Answer with what you have."


class SemanticToolHook(HookProvider):
    """Trim the agent's tools to the top-k most similar to the user's message, before every invocation."""

    def __init__(self, tools, top_k: int = 3, embedder=None):
        self.tools = list(tools)
        self.top_k = top_k
        self._by_name = {t.tool_name: t for t in self.tools}
        specs = [tool_spec(t.tool_name, t.tool_spec["description"]) for t in self.tools]
        self.selector = ToolSelector(specs, embedder or HashingEmbedder())
        self.last_selected: list[str] = []

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(BeforeInvocationEvent, self._trim)

    def _trim(self, event: BeforeInvocationEvent) -> None:
        query = query_from_messages(event.messages or getattr(event.agent, "messages", []))
        if not query:
            return  # nothing to rank on: leave the tools as they are
        self.last_selected = top_names(self.selector, query, self.top_k)
        _swap_registry(event.agent, [self._by_name[n] for n in self.last_selected])


class FallbackToolHook(SemanticToolHook):
    """Top-k, but when the best similarity is below ``min_score`` the selector is unsure: offer ALL tools.

    Trades tokens for recall on the requests the hashing embedder cannot place. ``fallbacks`` counts them."""

    def __init__(self, tools, top_k: int = 3, min_score: float = 0.35, embedder=None):
        super().__init__(tools, top_k=top_k, embedder=embedder)
        self.min_score = min_score
        self.fallbacks = 0
        self.last_fell_back = False

    def _trim(self, event: BeforeInvocationEvent) -> None:
        query = query_from_messages(event.messages or getattr(event.agent, "messages", []))
        if not query:
            return
        names, _, self.last_fell_back = select_with_fallback(self.selector, query, self.top_k, self.min_score)
        self.fallbacks += self.last_fell_back
        self.last_selected = names
        _swap_registry(event.agent, [self._by_name[n] for n in names])


class LLMDecisionToolHook(HookProvider):
    """One typed decision picks the single tool, then only that tool is sent (shape of DeciderToolHook in chat_decider.py).

    The decision is a model call on token_lab.get_model(). Its usage is kept in ``last_usage`` when the
    provider reports it, otherwise None (printed as "not reported", never as 0).
    """

    def __init__(self, tools, model=None):
        from strands.decisions import LLMDecisionModel
        from token_lab import get_model

        self.tools = list(tools)
        self._by_name = {t.tool_name: t for t in self.tools}
        self._dm = LLMDecisionModel(model=model or get_model())
        lines = "\n".join(f"- {t.tool_name}: {t.tool_spec['description']}" for t in self.tools)
        self._question = f"Which tool best answers this request?\n{lines}"
        self.last_selected: list[str] = []
        self.last_usage: dict | None = None
        self.decision_errors = 0

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(BeforeInvocationEvent, self._trim)

    def decide(self, query: str):
        """Returns (tool name or None, usage dict or None). None means the model was uncertain or the call failed."""
        from strands.decisions import Uncertain

        q = {"tool": {"question": self._question, "choices": list(self._by_name), "uncertainty": False}}

        def run():
            return asyncio.run(self._dm.ask(query, q))

        # The hook runs inside the agent's event loop; asyncio.run needs its own thread.
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
            res = ex.submit(run).result()
        ans = res.answers["tool"]
        return (None if isinstance(ans, Uncertain) else str(ans)), (dict(res.usage) if res.usage else None)

    def _trim(self, event: BeforeInvocationEvent) -> None:
        query = query_from_messages(event.messages or getattr(event.agent, "messages", []))
        if not query:
            return
        try:
            name, self.last_usage = self.decide(query)
        except Exception:
            name, self.last_usage = None, None
            self.decision_errors += 1
        if name not in self._by_name:
            # No usable decision: fall back to ALL tools rather than leaving the agent with none.
            self.last_selected = list(self._by_name)
            _swap_registry(event.agent, self.tools)
            return
        self.last_selected = [name]
        _swap_registry(event.agent, [self._by_name[name]])
