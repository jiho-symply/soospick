"""Solver layer: one IR, three backends (Gurobi, CPLEX, OR-Tools CP-SAT)."""
from .backends import BACKENDS, solve
from .ir import Model, Result, Row, Var

__all__ = ["Model", "Row", "Var", "Result", "solve", "BACKENDS"]
