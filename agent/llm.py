"""Nebius Token Factory client with a hard spend cap. Owner: Person 2.

NOT yet tested against the live API. First task: confirm the model IDs with GET /v1/models
and make one real chat() call.
"""
import os
import threading

DEFAULT_BASE_URL = "https://api.tokenfactory.nebius.com/v1/"


class BudgetExceeded(RuntimeError):
    """The process-wide spend cap (MAX_SPEND_USD) was reached."""


class LLMUnavailable(RuntimeError):
    """No API key configured."""


_lock = threading.Lock()
_client = None
_spent_usd = 0.0


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def spent_usd() -> float:
    return _spent_usd


def fast_model() -> str:
    return os.getenv("MODEL_FAST", "nvidia/Nemotron-3_5-Lightning")


def strong_model() -> str:
    # Nemotron 3.5 Super VL is the Nemotron model the hackathon's Nebius builder pack recommends.
    return os.getenv("MODEL_STRONG", "nvidia/Nemotron-3.5-Super-VL")


def _prices(model: str) -> tuple[float, float]:
    if model == strong_model():
        return _env_float("PRICE_STRONG_IN", 0.30), _env_float("PRICE_STRONG_OUT", 0.90)
    return _env_float("PRICE_FAST_IN", 0.06), _env_float("PRICE_FAST_OUT", 0.24)


def _get_client():
    global _client
    with _lock:
        if _client is None:
            key = os.getenv("NEBIUS_API_KEY", "").strip()
            if not key:
                raise LLMUnavailable("NEBIUS_API_KEY is not set")
            from openai import OpenAI  # imported lazily so mock mode needs no SDK

            _client = OpenAI(
                api_key=key,
                base_url=os.getenv("NEBIUS_BASE_URL", DEFAULT_BASE_URL),
                timeout=30.0,
                max_retries=1,
            )
        return _client


def chat(messages, *, model=None, tools=None, tool_choice=None, response_format=None,
         max_tokens=700, temperature=0.0):
    """One chat completion. Returns (message, cost_usd). Raises BudgetExceeded past the cap."""
    global _spent_usd
    if _spent_usd >= _env_float("MAX_SPEND_USD", 5.0):
        raise BudgetExceeded("spend cap reached")

    model = model or fast_model()
    kwargs = {
        "model": model,
        "messages": messages,
        "max_tokens": min(int(max_tokens), 2000),
        "temperature": temperature,
    }
    if tools:
        kwargs["tools"] = tools
        if tool_choice:
            kwargs["tool_choice"] = tool_choice
    if response_format:
        kwargs["response_format"] = response_format
    # The Nemotron models on Token Factory are reasoning models. Left alone they spend the whole
    # token budget thinking and return no content (measured 2 Dec 2026). "none" switches that
    # off: answers arrive in under a second. Set REASONING_EFFORT=low|medium to compare, or
    # empty to send nothing.
    effort = os.getenv("REASONING_EFFORT", "none").strip()
    if effort:
        kwargs["reasoning_effort"] = effort

    response = _get_client().chat.completions.create(**kwargs)

    usage = getattr(response, "usage", None)
    price_in, price_out = _prices(model)
    cost = 0.0
    if usage is not None:
        cost = ((usage.prompt_tokens or 0) * price_in + (usage.completion_tokens or 0) * price_out) / 1_000_000
    with _lock:
        _spent_usd += cost
    return response.choices[0].message, cost
