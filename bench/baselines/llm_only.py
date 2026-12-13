"""LLM-only direct rostering baseline skeleton (no solver Tool Calling, no RAG)."""

from __future__ import annotations

import json
import os
import time
import urllib.request
from typing import Any, Optional

from dotenv import load_dotenv

from bench.interface import StageResult


def _build_prompt(observation: dict[str, Any]) -> str:
    inst = observation["instance"]
    compact_obs = {
        "instance_id": inst["instance_id"],
        "as_of": observation["as_of"],
        "start_date": inst["start_date"],
        "end_date": inst["end_date"],
        "nurses": inst["nurses"],
        "rules": inst["rules"],
        "requests": observation["requests"],
        "fixed_assignments_count": len(observation.get("fixed_assignments", [])),
        "modifiable_dates": observation["modifiable_dates"],
    }
    return (
        "You are a hospital head nurse creating an INRC-II 28-day nurse roster directly without an external solver.\n"
        "Return ONLY valid JSON with keys: "
        '{"status": "feasible"|"infeasible", "parsed_requests": [...], "roster": [{"nurse_id": ..., "date": ..., "shift": ..., "skill": ...}, ...]}.\n'
        f"Observation:\n{json.dumps(compact_obs, ensure_ascii=False)}"
    )


def run_llm_only(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]] = None,
    time_limit: float = 60.0,
) -> StageResult:
    """Direct LLM baseline reading LLM_PROVIDER, LLM_MODEL, LLM_API_KEY from `.env`."""
    load_dotenv()
    t0 = time.perf_counter()
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    model = os.getenv("LLM_MODEL", "").strip()
    api_key = os.getenv("LLM_API_KEY", "").strip()

    if not api_key or not model:
        return StageResult(
            roster=None,
            status="error",
            message="LLM_API_KEY or LLM_MODEL is not configured in .env.",
            tool_calls=["llm_direct_call"],
            elapsed_sec=round(time.perf_counter() - t0, 4),
        )

    if provider not in {"", "openai"}:
        return StageResult(
            roster=None,
            status="error",
            message=f"Unsupported LLM_PROVIDER '{provider}' in llm_only baseline.",
            tool_calls=["llm_direct_call"],
            elapsed_sec=round(time.perf_counter() - t0, 4),
        )

    prompt = _build_prompt(observation)
    payload = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Accept-Encoding": "identity",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=max(300.0, float(time_limit))) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(body["choices"][0]["message"]["content"])
        usage = body.get("usage", {})
        return StageResult(
            roster=parsed.get("roster"),
            status=parsed.get("status", "feasible"),
            parsed_requests=parsed.get("parsed_requests"),
            message=parsed.get("message", "Direct LLM generation"),
            tool_calls=["llm_direct_call"],
            elapsed_sec=round(time.perf_counter() - t0, 4),
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
        )
    except Exception as exc:
        return StageResult(
            roster=None,
            status="error",
            message=f"llm_only call failed: {exc}",
            tool_calls=["llm_direct_call"],
            elapsed_sec=round(time.perf_counter() - t0, 4),
        )
