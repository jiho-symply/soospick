"""Independent Gold Oracle solver compiled directly from `data.modeling`."""

from __future__ import annotations

import time
from typing import Any, Optional

from bench.interface import StageResult
from data.modeling import build_modeling_answer, compile_model


def _decode_gold_roster(
    answer: dict[str, Any],
    var_values: dict[str, int],
) -> list[dict[str, Any]]:
    assigned: dict[tuple[str, str], tuple[str, str]] = {}
    for name, val in var_values.items():
        if val >= 1 and name.startswith("x|"):
            _, nid, d_str, shift, skill = name.split("|", 4)
            assigned[(nid, d_str)] = (shift, skill)

    params = answer["parameters"]
    roster: list[dict[str, Any]] = []
    for n in params["nurses"]:
        nid = n["nurse_id"]
        for d_str in params["dates"]:
            sh, sk = assigned.get((nid, d_str), ("OFF", None))
            roster.append({"nurse_id": nid, "date": d_str, "shift": sh, "skill": sk})
    return roster


def _solve_gold_cpsat(
    explicit: dict[str, Any],
    answer: dict[str, Any],
    time_limit_sec: float,
) -> StageResult:
    from ortools.sat.python import cp_model

    t0 = time.perf_counter()
    m = cp_model.CpModel()
    v = {
        name: m.NewIntVar(int(spec["lb"]), int(spec["ub"]), name)
        for name, spec in explicit["variables"].items()
    }
    for row in explicit["constraints"]:
        expr = sum(int(coeff) * v[vname] for vname, coeff in row["terms"])
        rhs = int(row["rhs"])
        sense = row["sense"]
        if sense == "==":
            m.Add(expr == rhs)
        elif sense == "<=":
            m.Add(expr <= rhs)
        elif sense == ">=":
            m.Add(expr >= rhs)
        else:
            raise ValueError(f"Unsupported constraint sense: {sense!r}")

    obj_terms = [
        int(t["coefficient"]) * v[t["variable"]]
        for t in explicit["objective"]["terms"]
        if int(t["coefficient"]) != 0
    ]
    if obj_terms:
        m.Minimize(sum(obj_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_sec)
    solver.parameters.num_workers = 8
    st = solver.Solve(m)
    elapsed = round(time.perf_counter() - t0, 4)

    status_map = {
        cp_model.OPTIMAL: "optimal",
        cp_model.FEASIBLE: "feasible",
        cp_model.INFEASIBLE: "infeasible",
        cp_model.UNKNOWN: "timeout",
    }
    status = status_map.get(st, "error")
    roster = None
    if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        values = {name: int(solver.Value(var)) for name, var in v.items()}
        roster = _decode_gold_roster(answer, values)

    return StageResult(
        roster=roster,
        status=status,  # type: ignore[arg-type]
        message=f"[gold_cpsat] {solver.StatusName(st)}",
        tool_calls=["gold_oracle_cpsat"],
        elapsed_sec=elapsed,
    )


def _solve_gold_gurobi(
    explicit: dict[str, Any],
    answer: dict[str, Any],
    time_limit_sec: float,
) -> StageResult:
    import gurobipy as gp
    from gurobipy import GRB

    t0 = time.perf_counter()
    try:
        env = gp.Env(empty=True)
        env.setParam("OutputFlag", 0)
        env.start()
        m = gp.Model(env=env)
        m.Params.TimeLimit = float(time_limit_sec)
        v = {
            name: m.addVar(
                lb=int(spec["lb"]),
                ub=int(spec["ub"]),
                vtype=GRB.BINARY if (int(spec["lb"]), int(spec["ub"])) == (0, 1) else GRB.INTEGER,
                name=name,
            )
            for name, spec in explicit["variables"].items()
        }
        sense_map = {"==": GRB.EQUAL, "<=": GRB.LESS_EQUAL, ">=": GRB.GREATER_EQUAL}
        for row in explicit["constraints"]:
            expr = gp.LinExpr([int(c) for _, c in row["terms"]], [v[n] for n, _ in row["terms"]])
            m.addLConstr(expr, sense_map[row["sense"]], int(row["rhs"]), name=row["row_id"])

        obj = gp.LinExpr(
            [int(t["coefficient"]) for t in explicit["objective"]["terms"]],
            [v[t["variable"]] for t in explicit["objective"]["terms"]],
        )
        m.setObjective(obj, GRB.MINIMIZE)
        m.optimize()
    except gp.GurobiError as exc:
        return StageResult(
            status="error",
            message=f"[gold_gurobi] GurobiError: {exc}",
            tool_calls=["gold_oracle_gurobi"],
            elapsed_sec=round(time.perf_counter() - t0, 4),
        )

    elapsed = round(time.perf_counter() - t0, 4)
    st = m.Status
    if st == GRB.OPTIMAL:
        status = "optimal"
    elif st in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
        status = "infeasible"
    elif st == GRB.TIME_LIMIT:
        status = "feasible" if m.SolCount > 0 else "timeout"
    else:
        status = "feasible" if m.SolCount > 0 else "error"

    roster = None
    if m.SolCount > 0:
        values = {name: int(round(var.X)) for name, var in v.items()}
        roster = _decode_gold_roster(answer, values)

    return StageResult(
        roster=roster,
        status=status,  # type: ignore[arg-type]
        message=f"[gold_gurobi] status={st}",
        tool_calls=["gold_oracle_gurobi"],
        elapsed_sec=elapsed,
    )


def solve_gold_answer(
    answer: dict[str, Any],
    *,
    solver_name: str = "cpsat",
    time_limit_sec: float = 60.0,
) -> StageResult:
    """Solve a curated `data.modeling.build_modeling_answer()` specification directly."""
    explicit = compile_model(answer)
    if solver_name == "cpsat":
        return _solve_gold_cpsat(explicit, answer, time_limit_sec)
    if solver_name == "gurobi":
        return _solve_gold_gurobi(explicit, answer, time_limit_sec)
    raise ValueError(f"Unsupported oracle solver: {solver_name!r}")


def solve_inrc2_oracle(
    instance: dict[str, Any],
    *,
    additional_requests: Optional[list[dict[str, Any]]] = None,
    previous_roster: Optional[list[dict[str, Any]]] = None,
    as_of: Optional[str] = None,
    solver_name: str = "cpsat",
    time_limit_sec: float = 60.0,
    requests: Optional[list[dict[str, Any]]] = None,
) -> StageResult:
    """Solve an INRC-II 28-day instance via 서현's independent `data.modeling` answer key.

    Note: `build_modeling_answer` includes initial requests automatically, so if legacy
    `requests` (containing initial + event requests) is passed, initial request IDs are
    filtered out before passing `additional_requests`.
    """
    event_only = additional_requests
    if event_only is None and requests is not None:
        init_ids = {r["request_id"] for r in instance.get("initial_requests", [])}
        event_only = [r for r in requests if r.get("request_id") not in init_ids]

    answer = build_modeling_answer(
        instance["instance_id"],
        additional_requests=event_only or None,
        previous_roster=previous_roster,
        as_of=as_of,
    )
    return solve_gold_answer(answer, solver_name=solver_name, time_limit_sec=time_limit_sec)
