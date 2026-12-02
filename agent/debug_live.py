"""Debug helper: print what the live model actually returns, step by step. Owner: Person 2.

    python -m agent.debug_live "Boys' hooded rain jacket, woven polyester, PU coated"

Prints message shapes and truncated contents. Never prints the API key.
"""
import sys

from agent import classify as agent
from agent import llm


def main() -> None:
    description = sys.argv[1] if len(sys.argv) > 1 else "Boys' hooded rain jacket, 100% woven polyester with polyurethane coating"
    model = sys.argv[2] if len(sys.argv) > 2 else llm.fast_model()
    original = llm.chat

    def traced(messages, **kwargs):
        message, cost = original(messages, **kwargs)
        calls = [(c.function.name, str(c.function.arguments)[:200]) for c in (getattr(message, "tool_calls", None) or [])]
        content = getattr(message, "content", None)
        reasoning = getattr(message, "reasoning_content", None) or getattr(message, "reasoning", None)
        print(f"--- call model={kwargs.get('model')} tool_choice={kwargs.get('tool_choice')} cost=${cost:.6f}")
        print(f"    tool_calls={calls}")
        print(f"    content_len={len(content) if isinstance(content, str) else None} reasoning_len={len(reasoning) if isinstance(reasoning, str) else None}")
        if isinstance(content, str):
            print(f"    content_head={content[:300]!r}")
            print(f"    content_tail={content[-500:]!r}")
        return message, cost

    llm.chat = traced
    raw = agent._run_agent(description, {}, model)
    print("=== raw result")
    for key, value in raw.items():
        print(f"    {key}: {str(value)[:300]}")


if __name__ == "__main__":
    main()
