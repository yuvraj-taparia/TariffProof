"""Probe: which request option keeps a Nebius reasoning model from spending its budget on thinking.

    python -m agent.probe_reasoning [model]

Prints lengths and token counts only. Never prints the API key.
"""
import sys
import time

from agent import llm

PROMPT = [
    {"role": "system", "content": "Answer with one JSON object and nothing else."},
    {"role": "user", "content": 'A boys rain jacket of coated woven polyester. Reply as {"code6": "6 digits", "confidence": 0.0-1.0, "reasoning": "one sentence"}.'},
]
VARIANTS = {
    "baseline": {},
    "reasoning_effort=low": {"reasoning_effort": "low"},
    "reasoning_effort=none": {"reasoning_effort": "none"},
    "extra enable_thinking=False": {"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
    "extra thinking disabled": {"extra_body": {"thinking": {"type": "disabled"}}},
    "system /no_think": {"_system_suffix": " /no_think"},
    "system detailed thinking off": {"_system_suffix": " detailed thinking off"},
}


def main() -> None:
    model = sys.argv[1] if len(sys.argv) > 1 else llm.fast_model()
    client = llm._get_client()
    print(f"model={model}")
    for name, extra in VARIANTS.items():
        extra = dict(extra)
        messages = [dict(m) for m in PROMPT]
        suffix = extra.pop("_system_suffix", None)
        if suffix:
            messages[0]["content"] += suffix
        started = time.perf_counter()
        try:
            response = client.chat.completions.create(
                model=model, messages=messages, max_tokens=1500, temperature=0,
                response_format={"type": "json_object"}, **extra,
            )
            message = response.choices[0].message
            content = message.content
            reasoning = getattr(message, "reasoning_content", None) or getattr(message, "reasoning", None)
            usage = response.usage
            print(f"{name:32s} ok  {time.perf_counter() - started:5.1f}s  out_tokens={usage.completion_tokens:5d}  "
                  f"content_len={len(content) if content else 0:5d}  reasoning_len={len(reasoning) if reasoning else 0:5d}  "
                  f"finish={response.choices[0].finish_reason}  content={str(content)[:90]!r}")
        except Exception as exc:
            print(f"{name:32s} ERR {type(exc).__name__}: {str(exc)[:140]}")


if __name__ == "__main__":
    main()
