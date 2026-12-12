"""Shared interface contract between bench/, agent/, and baselines."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

RunStatus = Literal[
    "ok",
    "optimal",
    "feasible",
    "infeasible",
    "timeout",
    "error",
]


class StageResult(BaseModel):
    """Standard output returned by agent/ and baseline runners for a single planning stage.

    `roster` matches `data/README_forjiho.md`:
    list of {"nurse_id": str, "date": "YYYY-MM-DD", "shift": str, "skill": str | None}.
    """

    roster: Optional[list[dict[str, Any]]] = None
    status: RunStatus
    parsed_requests: Optional[list[dict[str, Any]]] = None
    message: str = ""
    retry_count: int = 0
    tool_calls: list[str] = Field(default_factory=list)
    elapsed_sec: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost_usd: float = 0.0
