"""2-Stage INRC-II benchmark runner following `data/README_forsoochan.md` §4."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

import pandas as pd

from bench.baselines import run_greedy, run_llm_only
from bench.evaluator import evaluate_parsed_requests, evaluate_roster
from bench.interface import StageResult
from bench.oracle_gurobi import solve_inrc2_gurobi
from data import generate_scenario, get_observation, load_expectations, load_instance

BENCH_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BENCH_DIR / "results"
OUTPUTS_DIR = BENCH_DIR.parent / "outputs"

DEFAULT_INSTANCES = ["inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"]
DEFAULT_SCENARIOS = [
    "single_sick",
    "advance_notice",
    "compound_disruption",
    "infeasible_shortage",
]
DEFAULT_SEEDS = [42]

DETERMINISTIC_STAGE1_RUNNERS = {"oracle", "greedy"}

RunnerFn = Callable[
    [dict[str, Any], Optional[list[dict[str, Any]]], float],
    StageResult,
]


def _run_oracle(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]],
    time_limit: float,
) -> StageResult:
    """Oracle runner: bypasses NL parsing using gold_requests and solves with Gurobi."""
    return solve_inrc2_gurobi(
        observation["instance"],
        requests=gold_requests,
        previous_roster=observation["current_roster"] or None,
        as_of=observation["as_of"] if observation["current_roster"] else None,
        time_limit_sec=time_limit,
    )


def _load_agent_runner() -> RunnerFn:
    """Hook for teammate's `agent/` entrypoint once implemented."""
    raise RuntimeError(
        "agent/ is not implemented yet. Connect agent/ here in bench/run_bench.py:_load_agent_runner()."
    )


RUNNERS: dict[str, RunnerFn] = {
    "oracle": _run_oracle,
    "greedy": run_greedy,
    "llm_only": run_llm_only,
}


def run_benchmark(
    runner_names: list[str],
    instances: list[str],
    scenarios: list[str],
    seeds: list[int],
    time_limit_sec: float = 15.0,
    save_results: bool = False,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    raw_logs: list[dict[str, Any]] = []

    # Cache oracle Stage 1 soft objective per instance_id for optimality gap comparison
    oracle_stage1_cache: dict[str, Optional[float]] = {}
    # Cache deterministic Stage 1 (res1, ev1, parse1) by (runner, inst_id)
    stage1_cache: dict[tuple[str, str], tuple[StageResult, dict[str, Any], Optional[dict[str, Any]]]] = {}

    for inst_id in instances:
        inst = load_instance(inst_id)
        for sc_id in scenarios:
            for seed in seeds:
                case = generate_scenario(inst_id, sc_id, seed)
                gold = load_expectations(case)
                init_gold = gold["initial_requests"]
                event_date = case["events"][0]["announced_on"] if case["events"] else None
                expected_so_far = list(init_gold)
                if event_date:
                    for ev_item in case["events"]:
                        if ev_item["announced_on"] <= event_date:
                            expected_so_far.extend(gold["events"][ev_item["event_id"]]["requests"])

                if inst_id not in oracle_stage1_cache and "oracle" not in runner_names:
                    obs1_tmp = get_observation(case, inst["start_date"])
                    res1_tmp = _run_oracle(obs1_tmp, init_gold, time_limit_sec)
                    ev1_tmp = evaluate_roster(res1_tmp.roster, inst, expected_requests=init_gold)
                    oracle_stage1_cache[inst_id] = ev1_tmp.get("soft_total")
                    stage1_cache[("oracle", inst_id)] = (res1_tmp, ev1_tmp, None)

                for rname in runner_names:
                    runner = _load_agent_runner() if rname == "agent" else RUNNERS[rname]

                    # ---- Stage 1: Initial Planning (2027-02-01) ----
                    cache_key = (rname, inst_id)
                    if rname in DETERMINISTIC_STAGE1_RUNNERS and cache_key in stage1_cache:
                        res1, ev1, parse1 = stage1_cache[cache_key]
                    else:
                        obs1 = get_observation(case, inst["start_date"])
                        res1 = runner(obs1, init_gold if rname == "oracle" else None, time_limit_sec)
                        oracle_ref1 = oracle_stage1_cache.get(inst_id)
                        ev1 = evaluate_roster(
                            res1.roster,
                            inst,
                            expected_requests=init_gold,
                            oracle_obj=oracle_ref1,
                        )
                        parse1 = (
                            evaluate_parsed_requests(res1.parsed_requests, init_gold)
                            if rname != "oracle"
                            else None
                        )
                        if rname == "oracle" and inst_id not in oracle_stage1_cache:
                            oracle_stage1_cache[inst_id] = ev1.get("soft_total")
                        if rname in DETERMINISTIC_STAGE1_RUNNERS:
                            stage1_cache[cache_key] = (res1, ev1, parse1)

                    records.append(
                        {
                            "runner": rname,
                            "case_id": case["scenario_id"],
                            "instance": inst_id,
                            "scenario": sc_id,
                            "seed": seed,
                            "stage": "1_initial",
                            "as_of": inst["start_date"],
                            "status": res1.status,
                            "valid": ev1["valid"],
                            "hard_errors": ev1["hard_error_count"],
                            "soft_total": ev1.get("soft_total"),
                            "gap_pct": ev1.get("optimality_gap_pct"),
                            "changes": None,
                            "night_std": ev1.get("night_std"),
                            "weekend_std": ev1.get("weekend_std"),
                            "parse_exact_rate": parse1["exact_match_rate"] if parse1 else None,
                            "elapsed_sec": res1.elapsed_sec,
                            "retry_count": res1.retry_count,
                            "tokens": res1.prompt_tokens + res1.completion_tokens,
                        }
                    )

                    # ---- Stage 2: Rerostering on event_date (only if Stage 1 roster exists) ----
                    res2: Optional[StageResult] = None
                    ev2: Optional[dict[str, Any]] = None
                    parse2: Optional[dict[str, Any]] = None

                    if res1.roster is not None and event_date is not None:
                        obs2 = get_observation(case, event_date, res1.roster)
                        res2 = runner(
                            obs2,
                            expected_so_far if rname == "oracle" else None,
                            time_limit_sec,
                        )
                        ev2 = evaluate_roster(
                            res2.roster,
                            inst,
                            previous_roster=res1.roster,
                            as_of=event_date,
                            expected_requests=expected_so_far,
                        )
                        parse2 = (
                            evaluate_parsed_requests(res2.parsed_requests, expected_so_far)
                            if rname != "oracle"
                            else None
                        )
                        records.append(
                            {
                                "runner": rname,
                                "case_id": case["scenario_id"],
                                "instance": inst_id,
                                "scenario": sc_id,
                                "seed": seed,
                                "stage": "2_reroster",
                                "as_of": event_date,
                                "status": res2.status,
                                "valid": ev2["valid"],
                                "hard_errors": ev2["hard_error_count"],
                                "soft_total": ev2.get("soft_total"),
                                "gap_pct": ev2.get("optimality_gap_pct"),
                                "changes": ev2.get("changes_from_base"),
                                "night_std": ev2.get("night_std"),
                                "weekend_std": ev2.get("weekend_std"),
                                "parse_exact_rate": parse2["exact_match_rate"] if parse2 else None,
                                "elapsed_sec": res2.elapsed_sec,
                                "retry_count": res2.retry_count,
                                "tokens": res2.prompt_tokens + res2.completion_tokens,
                            }
                        )

                    raw_logs.append(
                        {
                            "runner": rname,
                            "case_id": case["scenario_id"],
                            "instance": inst_id,
                            "scenario": sc_id,
                            "seed": seed,
                            "stage1": {
                                "result": res1.model_dump(exclude={"roster"}),
                                "eval": ev1,
                                "parse": parse1,
                            },
                            "stage2": (
                                {
                                    "result": res2.model_dump(exclude={"roster"}),
                                    "eval": ev2,
                                    "parse": parse2,
                                }
                                if res2 is not None
                                else None
                            ),
                        }
                    )

    df = pd.DataFrame(records)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    (OUTPUTS_DIR / f"bench_inrc2_{ts}.json").write_text(
        json.dumps(raw_logs, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if save_results:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(RESULTS_DIR / "inrc2_summary.csv", index=False, encoding="utf-8-sig")
        (RESULTS_DIR / "inrc2_summary.md").write_text(
            build_markdown_summary(df), encoding="utf-8"
        )

    return df, raw_logs


def build_markdown_summary(df: pd.DataFrame) -> str:
    lines = ["# INRC-II 2-Stage Benchmark Summary\n", "## Aggregate by Runner\n"]
    agg_rows = []
    for rname, grp in df.groupby("runner", sort=False):
        s1 = grp[grp["stage"] == "1_initial"]
        s2_norm = grp[(grp["stage"] == "2_reroster") & (grp["scenario"] != "infeasible_shortage")]
        s2_inf = grp[(grp["stage"] == "2_reroster") & (grp["scenario"] == "infeasible_shortage")]
        inf_detected = int((s2_inf["status"] == "infeasible").sum()) if len(s2_inf) else 0
        agg_rows.append(
            {
                "Runner": rname,
                "S1 Valid": f"{int(s1['valid'].sum())}/{len(s1)}",
                "S1 Avg Hard Err": f"{s1['hard_errors'].dropna().mean():.1f}" if s1["hard_errors"].notna().any() else "-",
                "S1 Avg Soft": f"{s1['soft_total'].dropna().mean():.1f}" if s1["soft_total"].notna().any() else "-",
                "S2 Normal Valid": f"{int(s2_norm['valid'].sum())}/{len(s2_norm)}",
                "S2 Avg Hard Err": f"{s2_norm['hard_errors'].dropna().mean():.1f}" if s2_norm["hard_errors"].notna().any() else "-",
                "S2 Avg Soft": f"{s2_norm['soft_total'].dropna().mean():.1f}" if s2_norm["soft_total"].notna().any() else "-",
                "S2 Avg Changes": f"{s2_norm['changes'].dropna().mean():.1f}" if s2_norm["changes"].notna().any() else "-",
                "S2 Infeasible Detected": f"{inf_detected}/{len(s2_inf)}",
                "Avg Time (s)": f"{grp['elapsed_sec'].mean():.3f}",
            }
        )
    lines.append(pd.DataFrame(agg_rows).to_markdown(index=False))

    lines.append("\n\n## Aggregate by Runner & Instance\n")
    inst_rows = []
    for (rname, inst_id), grp in df.groupby(["runner", "instance"], sort=False):
        s1 = grp[grp["stage"] == "1_initial"]
        s2_norm = grp[(grp["stage"] == "2_reroster") & (grp["scenario"] != "infeasible_shortage")]
        s2_inf = grp[(grp["stage"] == "2_reroster") & (grp["scenario"] == "infeasible_shortage")]
        inst_rows.append(
            {
                "Runner": rname,
                "Instance": inst_id,
                "S1 Valid": f"{int(s1['valid'].sum())}/{len(s1)}",
                "S1 Avg Hard Err": f"{s1['hard_errors'].dropna().mean():.1f}" if s1["hard_errors"].notna().any() else "-",
                "S1 Avg Soft": f"{s1['soft_total'].dropna().mean():.1f}" if s1["soft_total"].notna().any() else "-",
                "S2 Normal Valid": f"{int(s2_norm['valid'].sum())}/{len(s2_norm)}",
                "S2 Avg Changes": f"{s2_norm['changes'].dropna().mean():.1f}" if s2_norm["changes"].notna().any() else "-",
                "S2 Infeasible Detected": f"{int((s2_inf['status'] == 'infeasible').sum())}/{len(s2_inf)}",
                "Avg Time (s)": f"{grp['elapsed_sec'].mean():.3f}",
            }
        )
    lines.append(pd.DataFrame(inst_rows).to_markdown(index=False))

    lines.append("\n\n## Per-Case Results\n")
    cols = [
        "runner",
        "instance",
        "scenario",
        "seed",
        "stage",
        "as_of",
        "status",
        "valid",
        "hard_errors",
        "soft_total",
        "changes",
        "elapsed_sec",
    ]
    lines.append(df[cols].to_markdown(index=False))
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run INRC-II 2-stage benchmark for soospick.")
    parser.add_argument(
        "--runners",
        nargs="+",
        default=["oracle", "greedy"],
        choices=["oracle", "greedy", "llm_only", "agent"],
    )
    parser.add_argument("--instances", nargs="+", default=DEFAULT_INSTANCES)
    parser.add_argument("--scenarios", nargs="+", default=DEFAULT_SCENARIOS)
    parser.add_argument("--seeds", nargs="+", type=int, default=DEFAULT_SEEDS)
    parser.add_argument("--time-limit", type=float, default=15.0)
    parser.add_argument("--save-results", action="store_true")
    args = parser.parse_args()

    df, _ = run_benchmark(
        runner_names=args.runners,
        instances=args.instances,
        scenarios=args.scenarios,
        seeds=args.seeds,
        time_limit_sec=args.time_limit,
        save_results=args.save_results,
    )
    print(build_markdown_summary(df))


if __name__ == "__main__":
    main()
