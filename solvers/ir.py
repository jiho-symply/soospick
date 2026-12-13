"""Solver-neutral intermediate representation (IR) for integer linear models.

Every model is: integer variables, linear rows with integer coefficients, and a
minimisation objective. A row marked ``soft`` gets slack variables added by the
backend, and the slack is charged ``weight`` per unit in the objective, so the
same IR compiles identically for Gurobi, CPLEX and CP-SAT.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Sense = Literal["<=", ">=", "=="]
Status = Literal["OPTIMAL", "FEASIBLE", "INFEASIBLE", "TIMEOUT", "ERROR"]


@dataclass
class Var:
    name: str
    lb: int = 0
    ub: int = 1


@dataclass
class Row:
    name: str
    terms: list[tuple[str, int]]
    sense: Sense
    rhs: int
    group: str                 # spec / rule id the row belongs to
    soft: bool = False
    weight: int = 0            # penalty per unit of slack (soft rows only)


@dataclass
class Model:
    vars: dict[str, Var] = field(default_factory=dict)
    rows: list[Row] = field(default_factory=list)
    objective: list[tuple[str, int]] = field(default_factory=list)

    def add_var(self, name: str, lb: int = 0, ub: int = 1) -> str:
        self.vars.setdefault(name, Var(name, lb, ub))
        return name

    def add_row(self, row: Row) -> None:
        self.rows.append(row)

    def size(self) -> dict:
        n_slack = sum(2 if r.sense == "==" else 1 for r in self.rows if r.soft)
        return {"vars": len(self.vars) + n_slack, "rows": len(self.rows)}


@dataclass
class Result:
    status: Status
    solver: str
    objective: float | None = None
    values: dict[str, int] = field(default_factory=dict)
    slack: dict[str, int] = field(default_factory=dict)    # soft row name -> slack used
    seconds: float = 0.0
    message: str = ""

    @property
    def has_solution(self) -> bool:
        return self.status in ("OPTIMAL", "FEASIBLE")
