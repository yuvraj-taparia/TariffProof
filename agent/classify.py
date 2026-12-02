"""classify(): the single entry point used by the API and by the benchmark. Owner: Person 2.

    classify(description, answers=None, model=None) -> dict matching contract/schema.json

mock mode (default): canned fixtures, no API key, lets everyone build in parallel.
live mode: the Nemotron tool-calling agent. PLACEHOLDER, see _classify_live().

Whatever the model returns always passes through guard.enforce() before leaving this module.
"""
import copy
import json
import os
import time
from pathlib import Path

from agent import guard
from core import search

FIXTURES = Path(__file__).resolve().parent.parent / "contract" / "fixtures"
MAX_STEPS = 4  # hard cap on agent tool-call rounds

# Tool allowlist for the live agent (OpenAI function-calling format). Nothing else is callable.
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_rulings",
            "description": "Search precedent customs rulings similar to a product description.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}, "k": {"type": "integer", "minimum": 1, "maximum": 8}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ruling",
            "description": "Read the full text of one ruling by its ID.",
            "parameters": {
                "type": "object",
                "properties": {"ruling_id": {"type": "string"}},
                "required": ["ruling_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ask_user",
            "description": "Ask the user ONE clarifying question when material or use is missing.",
            "parameters": {
                "type": "object",
                "properties": {"question": {"type": "string"}},
                "required": ["question"],
            },
        },
    },
]

_MOCK_KEYWORDS = (
    ("jacket", ("jacket", "coat", "anorak", "parka", "jacke")),
    ("headphones", ("headphone", "earbud", "earphone", "headset", "kopfh")),
)
_fixture_cache: dict[str, dict] = {}


def mode() -> str:
    return "live" if os.getenv("TARIFFPROOF_MODE", "mock").strip().lower() == "live" else "mock"


def classify(description: str, answers: dict[str, str] | None = None, model: str | None = None) -> dict:
    started = time.perf_counter()
    if mode() == "live":
        raw = _classify_live(description, answers or {}, model)
    else:
        raw = _classify_mock(description, answers or {})
    result = guard.enforce(raw, search.ruling_exists)
    result["mode"] = mode()
    result["latency_ms"] = int((time.perf_counter() - started) * 1000)
    return result


def _fixture(name: str) -> dict:
    if name not in _fixture_cache:
        _fixture_cache[name] = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    return copy.deepcopy(_fixture_cache[name])


def _classify_mock(description: str, answers: dict[str, str]) -> dict:
    text = description.lower()
    for name, words in _MOCK_KEYWORDS:
        if any(word in text for word in words):
            return _fixture(name)
    raw = _fixture("ambiguous")
    if answers:
        raw["question"] = None
        raw["reasoning"] = (
            "MOCK DATA. Your answer was received. In live mode the agent would now search "
            "precedents again with it. This item stays flagged for review."
        )
    return raw


def _classify_live(description: str, answers: dict[str, str], model: str | None) -> dict:
    """TODO(Person 2): the Nemotron agent loop.

    1. messages = [system: guard.SYSTEM_RULES,
                   user: guard.wrap_untrusted(description) + any answers, each also wrapped]
    2. Loop at most MAX_STEPS times: llm.chat(messages, model=model, tools=TOOLS).
       Execute ONLY the three tools above (search.search_rulings / search.get_ruling /
       ask_user). Unknown tool name -> return an abstention. Truncate every tool result
       before appending it; tool results are untrusted data too.
       ask_user -> stop and return {"abstain": True, "question": ...}.
    3. Parse the final message as JSON. On parse failure return {} (guard turns it into an abstention).
    4. Add "model" and the summed "cost_usd" to the dict.
    5. If confidence < guard.min_confidence(): rerun once with llm.strong_model(), keep the better.
    Return the raw dict; classify() runs guard.enforce() on it.
    """
    raise NotImplementedError("live agent not implemented yet")
