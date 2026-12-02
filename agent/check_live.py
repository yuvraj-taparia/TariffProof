"""One-command live check against Nebius Token Factory. Owner: Person 2.

    export NEBIUS_API_KEY=...        (PowerShell: $env:NEBIUS_API_KEY = "...")
    python -m agent.check_live

Checks, in order: the key works, the configured model IDs exist, a plain chat call returns
text and a plausible cost, the model emits tool calls, tool_choice="none" is accepted, and
one full agent run returns a contract-valid answer. The key itself is never printed.

NOT run yet by the person who wrote the agent (no key on that machine). Run this first.
"""
import os
import sys

from agent import llm
from agent.classify import TOOLS, classify


def _step(title: str) -> None:
    print(f"\n== {title}")


def main() -> int:
    if not os.getenv("NEBIUS_API_KEY", "").strip():
        print("NEBIUS_API_KEY is not set. Export it in this shell and run again.")
        return 2
    failures = 0

    _step("1. Models visible to this key")
    try:
        ids = sorted(model.id for model in llm._get_client().models.list())
        print(f"{len(ids)} models. Nemotron: {[i for i in ids if 'emotron' in i] or 'none found'}")
        for label, wanted in (("MODEL_FAST", llm.fast_model()), ("MODEL_STRONG", llm.strong_model())):
            ok = wanted in ids
            failures += not ok
            print(f"  {label}={wanted}: {'OK' if ok else 'NOT FOUND - fix the ID in your environment'}")
    except Exception as exc:
        failures += 1
        print(f"  FAILED: {type(exc).__name__}: {str(exc)[:300]}")

    _step("2. Plain chat call")
    try:
        message, cost = llm.chat([{"role": "user", "content": "Reply with the single word: ok"}], max_tokens=50)
        print(f"  reply={str(message.content)[:80]!r} cost=${cost:.6f}")
    except Exception as exc:
        failures += 1
        print(f"  FAILED: {type(exc).__name__}: {str(exc)[:300]}")

    _step("3. Tool calling")
    probe = [{"role": "user", "content": "Find precedent rulings for a boys' rain jacket of coated woven polyester."}]
    try:
        message, _ = llm.chat(probe, tools=TOOLS, max_tokens=300)
        calls = [call.function.name for call in (message.tool_calls or [])]
        print(f"  tool calls: {calls or 'NONE - the model answered in text; the agent will still work but will not search'}")
        failures += not calls
    except Exception as exc:
        failures += 1
        print(f"  FAILED: {type(exc).__name__}: {str(exc)[:300]}")

    _step('4. tool_choice="none" (used for the forced final answer)')
    try:
        llm.chat(probe, tools=TOOLS, tool_choice="none", max_tokens=100)
        print("  accepted")
    except Exception as exc:
        print(f"  rejected ({type(exc).__name__}). Fine: the agent falls back to a call without tools.")

    _step("5. Full agent run")
    os.environ["TARIFFPROOF_MODE"] = "live"
    os.environ["CLASSIFY_CACHE"] = "0"
    try:
        result = classify("Boys' hooded rain jacket, 100% woven polyester with polyurethane coating")
        print(f"  code6={result['code6']} abstain={result['abstain']} confidence={result['confidence']} "
              f"citations={[c['ruling_id'] for c in result['citations']]}")
        print(f"  model={result['model']} cost=${result['cost_usd']:.6f} latency={result['latency_ms']} ms")
        print(f"  reasoning: {result['reasoning'][:300]}")
        if result["question"]:
            print(f"  question: {result['question']}")
    except Exception as exc:
        failures += 1
        print(f"  FAILED: {type(exc).__name__}: {str(exc)[:300]}")

    print(f"\nTotal spent in this check: ${llm.spent_usd():.6f}")
    print("ALL CHECKS PASSED" if not failures else f"{failures} CHECK(S) FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
