"""Full INRC-II S1-S7 Oracle solver using `agent.inrc2_model` + `solvers.solve`."""

from __future__ import annotations

import time
from typing import Any, Optional

from agent.inrc2_model import build_model, decode
from agent.spec import default_spec
from bench.interface import StageResult
from data import normalize_requests, resolve_requests
from solvers import solve


def solve_inrc2_oracle(
    instance: dict[str, Any],
    *,
    requests: Optional[list[dict[str, Any]]] = None,
    previous_roster: Optional[list[dict[str, Any]]] = None,
    as_of: Optional[str] = None,
    solver_name: str = "cpsat",
    time_limit_sec: float = 15.0,
) -> StageResult:
    """Solve an INRC-II 28-day instance using the complete S1-S7 formulation."""
    t0 = time.perf_counter()
    active: list[dict[str, Any]] = []
    if requests:
        norm = normalize_requests(requests, {"instance": instance})
        if norm.get("status") != "ok":
            return StageResult(
                status="error",
                message=f"Invalid requests passed to oracle: {norm}",
                tool_calls=[f"oracle_{solver_name}"],
                elapsed_sec=round(time.perf_counter() - t0, 4),
            )
        active = resolve_requests(norm["requests"])

    problem = "rerostering" if (previous_roster is not None and as_of is not None) else "rostering"
    spec = default_spec(instance, problem, active)
    built = build_model(
        instance,
        active,
        spec,
        previous_roster=previous_roster,
        as_of=as_of,
    )
    res = solve(built.model, solver_name, time_limit=time_limit_sec)
    elapsed = round(time.perf_counter() - t0, 4)

    status_map = {
        "OPTIMAL": "optimal",
        "FEASIBLE": "feasible",
        "INFEASIBLE": "infeasible",
        "TIMEOUT": "timeout",
        "ERROR": "error",
    }
    st = status_map.get(res.status, "error")
    roster = decode(built, res.values) if res.has_solution else None
    return StageResult(
        roster=roster,
        status=st,  # type: ignore[arg-type]
        message=f"[{solver_name}] {res.status}: {res.message}",
        tool_calls=[f"oracle_{solver_name}"],
        elapsed_sec=elapsed,
    )
