"""Backend solver comparison benchmark (CP-SAT vs Gurobi vs CPLEX) on INRC-II wards."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from agent.inrc2_model import build_model, decode
from agent.spec import default_spec
from bench.evaluator import evaluate_roster
from data import generate_scenario, load_expectations, load_instance, resolve_requests
from solvers import solve

BENCH_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BENCH_DIR / "results"
OUTPUTS_DIR = BENCH_DIR.parent / "outputs"

DEFAULT_INSTANCES = ["inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"]
DEFAULT_SOLVERS = ["cpsat", "gurobi"]


def run_solver_benchmark(
    instances: list[str],
    solvers: list[str],
    time_limit_sec: float = 60.0,
    save_results: bool = False,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for inst_id in instances:
        inst = load_instance(inst_id)
        case = generate_scenario(inst_id, "single_sick", seed=42)
        gold_init = load_expectations(case)["initial_requests"]
        active = resolve_requests(gold_init)
        spec = default_spec(inst, "rostering", active)
        built = build_model(inst, active, spec)
        n_vars = len(built.model.vars)
        n_rows = len(built.model.rows)

        for sname in solvers:
            res = solve(built.model, sname, time_limit=time_limit_sec)
            roster = decode(built, res.values) if res.has_solution else None
            ev = evaluate_roster(roster, inst, expected_requests=gold_init) if roster is not None else {}
            rows.append(
                {
                    "instance": inst_id,
                    "n_nurses": len(inst["nurses"]),
                    "solver": sname,
                    "n_vars": n_vars,
                    "n_rows": n_rows,
                    "status": res.status,
                    "valid": bool(ev.get("valid", False)),
                    "hard_errors": ev.get("hard_error_count"),
                    "soft_total": ev.get("soft_total"),
                    "s1_cov": ev.get("s1_optimal_coverage"),
                    "s2_shift": ev.get("s2_consecutive_same_shift"),
                    "s2_work": ev.get("s2_consecutive_work"),
                    "s3_off": ev.get("s3_consecutive_off"),
                    "s4_pref": ev.get("s4_preferences"),
                    "s5_wknd": ev.get("s5_complete_weekends"),
                    "s6_tot": ev.get("s6_total_assignments"),
                    "s7_wk": ev.get("s7_working_weekends"),
                    "solve_sec": round(res.seconds, 3),
                    "message": res.message[:120],
                }
            )

    df = pd.DataFrame(rows)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    (OUTPUTS_DIR / f"solver_bench_{ts}.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if save_results:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(RESULTS_DIR / "solver_comparison.csv", index=False, encoding="utf-8-sig")
        (RESULTS_DIR / "solver_comparison.md").write_text(
            build_solver_markdown(df), encoding="utf-8"
        )
    return df


def build_solver_markdown(df: pd.DataFrame) -> str:
    cols = [
        "instance",
        "n_nurses",
        "solver",
        "n_vars",
        "n_rows",
        "status",
        "valid",
        "hard_errors",
        "soft_total",
        "solve_sec",
    ]
    return "# Solver Backend Comparison (Stage 1 Initial Rostering)\n\n" + df[cols].to_markdown(index=False) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare solver backends on INRC-II Stage 1.")
    parser.add_argument("--instances", nargs="+", default=DEFAULT_INSTANCES)
    parser.add_argument("--solvers", nargs="+", default=DEFAULT_SOLVERS)
    parser.add_argument("--time-limit", type=float, default=60.0)
    parser.add_argument("--save-results", action="store_true")
    args = parser.parse_args()

    df = run_solver_benchmark(
        instances=args.instances,
        solvers=args.solvers,
        time_limit_sec=args.time_limit,
        save_results=args.save_results,
    )
    print(build_solver_markdown(df))


if __name__ == "__main__":
    main()
