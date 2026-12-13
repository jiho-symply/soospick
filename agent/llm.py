"""LLM access: provider/model come from .env so Gemma (dev) and Luna (eval) share one code path."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import AIMessage

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

_override = None   # tests inject a fake chat model here


def set_llm(llm) -> None:
    global _override
    _override = llm


def get_llm():
    if _override is not None:
        return _override
    from langchain.chat_models import init_chat_model

    provider = os.getenv("LLM_PROVIDER", "google_genai")
    model = os.getenv("LLM_MODEL", "gemma-4-31b-it")
    key = os.getenv("LLM_API_KEY") or None
    kwargs = {"timeout": float(os.getenv("LLM_TIMEOUT", "180")),
              "max_retries": int(os.getenv("LLM_MAX_RETRIES", "2"))}
    # GPT-6 Luna accepts only its default temperature, so 0 is the default for Gemma only
    temperature = os.getenv("LLM_TEMPERATURE", "0" if provider == "google_genai" else "")
    if temperature:
        kwargs["temperature"] = float(temperature)
    if os.getenv("LLM_THINKING") and provider == "google_genai":   # minimal / low / high
        kwargs["thinking_level"] = os.environ["LLM_THINKING"]
    if os.getenv("LLM_REASONING") and provider == "openai":        # low / medium / high
        kwargs["reasoning_effort"] = os.environ["LLM_REASONING"]
    if provider == "openai":   # some Windows setups fail to decode zstd responses; ask for gzip instead
        kwargs["default_headers"] = {"Accept-Encoding": "gzip, deflate"}
    if key:
        kwargs["google_api_key" if provider == "google_genai" else "api_key"] = key
    return init_chat_model(model, model_provider=provider, **kwargs)


def is_transient(e: Exception) -> bool:
    s = str(e)
    return "402" not in s and any(x in s for x in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "INTERNAL"))


def with_retry(fn, tries: int = 3, wait: float = 6.0):
    """Run fn(); on a transient provider error wait and try again. Returns (result, retries used)."""
    import time
    for i in range(tries):
        try:
            return fn(), i
        except Exception as e:  # noqa: BLE001
            if not is_transient(e) or i == tries - 1:
                raise
            time.sleep(wait * (i + 1))


def invoke_retry(runnable, msgs, tries: int = 2, wait: float = 4.0):
    """Invoke, retrying once on transient provider errors (503 overload, 429 rate limit)."""
    import time
    for i in range(tries):
        try:
            return runnable.invoke(msgs)
        except Exception as e:  # noqa: BLE001
            transient = any(s in str(e) for s in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED"))
            if not transient or i == tries - 1 or "402" in str(e):
                raise
            time.sleep(wait * (i + 1))


def model_label() -> str:
    if _override is not None:
        return type(_override).__name__
    return f"{os.getenv('LLM_PROVIDER', 'google_genai')}:{os.getenv('LLM_MODEL', 'gemma-4-31b-it')}"


def text_of(msg: AIMessage) -> str:
    c = msg.content
    if isinstance(c, str):
        return c
    return "".join(p.get("text", "") if isinstance(p, dict) and p.get("type", "text") == "text" else
                   (p if isinstance(p, str) else "") for p in c)


def usage_of(msg: AIMessage) -> dict:
    u = getattr(msg, "usage_metadata", None) or {}
    return {"llm_calls": 1, "tokens_in": u.get("input_tokens", 0), "tokens_out": u.get("output_tokens", 0)}


def parse_json(text: str, schema):
    """Prompted JSON -> pydantic object. Works for providers without native schema enforcement."""
    t = re.sub(r"```(?:json)?", "", text)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < i:
        raise ValueError("JSON 객체를 찾지 못함")
    return schema.model_validate(json.loads(t[i:j + 1]))
