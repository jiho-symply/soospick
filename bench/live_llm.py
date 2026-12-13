"""Benchmark-side LLM wrapper for live evaluation without modifying `agent/llm.py`."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv


@contextmanager
def use_live_llm() -> Iterator[None]:
    """Configure `agent.llm` for live OpenAI models (e.g. gpt-6-luna) when needed.

    `agent/llm.py` passes `temperature=0`, which `gpt-6-luna` rejects (requires default 1),
    and `httpx2` + `zstandard` in some Windows environments hits a decompression error unless
    `Accept-Encoding: gzip, deflate` is sent. This context manager overrides `agent.llm`
    cleanly during benchmark execution and restores it on exit.
    """
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    model = os.getenv("LLM_MODEL", "").strip()
    api_key = os.getenv("LLM_API_KEY", "").strip()
    timeout = float(os.getenv("LLM_TIMEOUT", "180"))
    max_retries = int(os.getenv("LLM_MAX_RETRIES", "2"))

    if provider == "google_genai" or model.startswith(("gemini-", "gemma-")):
        g_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or api_key
        if not g_key or not model:
            yield
            return
        from langchain_google_genai import ChatGoogleGenerativeAI

        from agent.llm import set_llm

        llm = ChatGoogleGenerativeAI(
            model=model,
            google_api_key=g_key,
            temperature=0.0,
            timeout=timeout,
            max_retries=max_retries,
        )
        set_llm(llm)
        try:
            yield
        finally:
            set_llm(None)
        return

    if provider != "openai" or not api_key or not model:
        yield
        return

    from langchain_openai import ChatOpenAI

    from agent.llm import set_llm

    kwargs = {
        "model": model,
        "api_key": api_key,
        "timeout": timeout,
        "max_retries": max_retries,
        "default_headers": {"Accept-Encoding": "gzip, deflate"},
    }
    if os.getenv("LLM_REASONING"):
        kwargs["reasoning_effort"] = os.environ["LLM_REASONING"]
    llm = ChatOpenAI(**kwargs)
    set_llm(llm)
    try:
        yield
    finally:
        set_llm(None)
