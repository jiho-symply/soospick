"""Compile the IR to Gurobi, CPLEX (docplex) or OR-Tools CP-SAT and solve it."""
from __future__ import annotations

import time

from .ir import Model, Result

SLACK_UB = 10_000


def _slack_names(row) -> list[tuple[str, int]]:
    """(slack var name, sign in the row expression) for a soft row."""
    if row.sense == "<=":
        return [(f"s-|{row.name}", -1)]
    if row.sense == ">=":
        return [(f"s+|{row.name}", +1)]
    return [(f"s+|{row.name}", +1), (f"s-|{row.name}", -1)]


def _collect(result: Result, model: Model, value_of) -> None:
    result.values = {n: int(round(value_of(n))) for n in model.vars}
    for row in model.rows:
        if row.soft:
            used = sum(int(round(value_of(s))) for s, _ in _slack_names(row))
            if used:
                result.slack[row.name] = used


# --------------------------------------------------------------------- CP-SAT
def solve_cpsat(model: Model, time_limit: float) -> Result:
    from ortools.sat.python import cp_model

    t0 = time.perf_counter()
    m = cp_model.CpModel()
    v = {n: m.NewIntVar(x.lb, x.ub, n) for n, x in model.vars.items()}
    obj = [(v[n], c) for n, c in model.objective]
    for row in model.rows:
        expr = sum(c * v[n] for n, c in row.terms)
        if row.soft:
            for s, sign in _slack_names(row):
                v[s] = m.NewIntVar(0, SLACK_UB, s)
                expr = expr + sign * v[s]
                obj.append((v[s], row.weight))
        if row.sense == "<=":
            m.Add(expr <= row.rhs)
        elif row.sense == ">=":
            m.Add(expr >= row.rhs)
        else:
            m.Add(expr == row.rhs)
    if obj:
        m.Minimize(sum(c * x for x, c in obj))
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = float(time_limit)
    s.parameters.num_workers = 8
    st = s.Solve(m)
    status = {cp_model.OPTIMAL: "OPTIMAL", cp_model.FEASIBLE: "FEASIBLE",
              cp_model.INFEASIBLE: "INFEASIBLE", cp_model.UNKNOWN: "TIMEOUT"}.get(st, "ERROR")
    r = Result(status=status, solver="cpsat", seconds=time.perf_counter() - t0,
               message=s.StatusName(st))
    if r.has_solution:
        r.objective = s.ObjectiveValue() if obj else 0.0
        _collect(r, model, lambda n: s.Value(v[n]))
    return r


# --------------------------------------------------------------------- Gurobi
def solve_gurobi(model: Model, time_limit: float) -> Result:
    import gurobipy as gp
    from gurobipy import GRB

    t0 = time.perf_counter()
    try:
        env = gp.Env(empty=True)
        env.setParam("OutputFlag", 0)
        env.start()
        m = gp.Model(env=env)
        m.Params.TimeLimit = float(time_limit)
        v = {n: m.addVar(lb=x.lb, ub=x.ub,
                         vtype=GRB.BINARY if (x.lb, x.ub) == (0, 1) else GRB.INTEGER, name=n)
             for n, x in model.vars.items()}
        obj = gp.LinExpr([c for _, c in model.objective], [v[n] for n, _ in model.objective])
        for row in model.rows:
            expr = gp.LinExpr([c for _, c in row.terms], [v[n] for n, _ in row.terms])
            if row.soft:
                for s, sign in _slack_names(row):
                    v[s] = m.addVar(lb=0, ub=SLACK_UB, vtype=GRB.INTEGER, name=s)
                    expr.add(v[s], sign)
                    obj.add(v[s], row.weight)
            m.addLConstr(expr, {"<=": GRB.LESS_EQUAL, ">=": GRB.GREATER_EQUAL, "==": GRB.EQUAL}[row.sense],
                         row.rhs, name=row.name)
        m.setObjective(obj, GRB.MINIMIZE)
        m.optimize()
    except gp.GurobiError as e:   # e.g. size-limited pip licence
        return Result(status="ERROR", solver="gurobi", seconds=time.perf_counter() - t0, message=str(e))
    st = m.Status
    if st == GRB.OPTIMAL:
        status = "OPTIMAL"
    elif st in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
        status = "INFEASIBLE"
    elif st == GRB.TIME_LIMIT:
        status = "FEASIBLE" if m.SolCount > 0 else "TIMEOUT"
    else:
        status = "ERROR"
    r = Result(status=status, solver="gurobi", seconds=time.perf_counter() - t0, message=f"status={st}")
    if r.has_solution:
        r.objective = m.ObjVal
        _collect(r, model, lambda n: v[n].X)
    return r


# ---------------------------------------------------------------------- CPLEX
def solve_cplex(model: Model, time_limit: float) -> Result:
    from docplex.mp.model import Model as CpxModel

    t0 = time.perf_counter()
    try:
        m = CpxModel(name="roster", log_output=False)
        m.set_time_limit(float(time_limit))
        v = {n: (m.binary_var(name=n) if (x.lb, x.ub) == (0, 1)
                 else m.integer_var(lb=x.lb, ub=x.ub, name=n))
             for n, x in model.vars.items()}
        obj_terms = [(v[n], c) for n, c in model.objective]
        for row in model.rows:
            terms = [(v[n], c) for n, c in row.terms]
            if row.soft:
                for s, sign in _slack_names(row):
                    v[s] = m.integer_var(lb=0, ub=SLACK_UB, name=s)
                    terms.append((v[s], sign))
                    obj_terms.append((v[s], row.weight))
            expr = m.scal_prod([x for x, _ in terms], [c for _, c in terms])
            if row.sense == "<=":
                m.add_constraint(expr <= row.rhs, ctname=row.name)
            elif row.sense == ">=":
                m.add_constraint(expr >= row.rhs, ctname=row.name)
            else:
                m.add_constraint(expr == row.rhs, ctname=row.name)
        if obj_terms:
            m.minimize(m.scal_prod([x for x, _ in obj_terms], [c for _, c in obj_terms]))
        sol = m.solve()
    except Exception as e:  # docplex raises on community-edition size limits
        return Result(status="ERROR", solver="cplex", seconds=time.perf_counter() - t0, message=str(e))
    details = m.solve_details
    text = (details.status or "").lower()
    if sol is not None:
        status = "OPTIMAL" if "optimal" in text and "time limit" not in text else "FEASIBLE"
    elif "infeasible" in text:
        status = "INFEASIBLE"
    elif "time limit" in text:
        status = "TIMEOUT"
    else:
        status = "ERROR"
    r = Result(status=status, solver="cplex", seconds=time.perf_counter() - t0, message=details.status)
    if r.has_solution:
        r.objective = sol.objective_value
        _collect(r, model, lambda n: sol.get_value(v[n]))
    return r


BACKENDS = {"cpsat": solve_cpsat, "gurobi": solve_gurobi, "cplex": solve_cplex}


def solve(model: Model, solver: str = "cpsat", time_limit: float = 20.0) -> Result:
    """Solve the IR with the named solver ("cpsat", "gurobi" or "cplex")."""
    if solver not in BACKENDS:
        return Result(status="ERROR", solver=solver, message=f"unknown solver {solver!r}")
    try:
        return BACKENDS[solver](model, time_limit)
    except ImportError as e:
        return Result(status="ERROR", solver=solver, message=f"solver not installed: {e}")
