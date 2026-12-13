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
from bench.oracle_cpsat import solve_inrc2_oracle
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

DETERMINISTIC_STAGE1_RUNNERS = {"oracle", "oracle_gurobi", "greedy"}

RunnerFn = Callable[
    [dict[str, Any], Optional[list[dict[str, Any]]], float],
    StageResult,
]


def _run_oracle_cpsat(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]],
    time_limit: float,
) -> StageResult:
    """Full S1-S7 CP-SAT Oracle using gold_requests."""
    return solve_inrc2_oracle(
        observation["instance"],
        requests=gold_requests,
        previous_roster=observation["current_roster"] or None,
        as_of=observation["as_of"] if observation["current_roster"] else None,
        solver_name="cpsat",
        time_limit_sec=time_limit,
    )


def _run_oracle_gurobi(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]],
    time_limit: float,
) -> StageResult:
    """Full S1-S7 Gurobi Oracle using gold_requests."""
    return solve_inrc2_oracle(
        observation["instance"],
        requests=gold_requests,
        previous_roster=observation["current_roster"] or None,
        as_of=observation["as_of"] if observation["current_roster"] else None,
        solver_name="gurobi",
        time_limit_sec=time_limit,
    )


def _load_agent_runner() -> RunnerFn:
    from agent.pipeline import run_agent

    return run_agent


def _run_agent_no_rag(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]],
    time_limit: float,
) -> StageResult:
    from agent.pipeline import run_agent

    return run_agent(observation, gold_requests, time_limit, use_rag=False, max_retries=2)


def _run_agent_no_retry(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]],
    time_limit: float,
) -> StageResult:
    from agent.pipeline import run_agent

    return run_agent(observation, gold_requests, time_limit, use_rag=True, max_retries=0)


def _run_agent_offline(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]],
    time_limit: float,
) -> StageResult:
    """Run the full agent LangGraph pipeline with RuleLLM (offline smoke/ablation mode)."""
    from agent.llm import set_llm
    from agent.pipeline import run_agent
    from agent.tests.fakes import RuleLLM

    set_llm(RuleLLM())
    try:
        return run_agent(observation, gold_requests, time_limit, use_rag=True, max_retries=2)
    finally:
        set_llm(None)


RUNNERS: dict[str, RunnerFn] = {
    "oracle": _run_oracle_cpsat,
    "oracle_gurobi": _run_oracle_gurobi,
    "greedy": run_greedy,
    "llm_only": run_llm_only,
    "agent_no_rag": _run_agent_no_rag,
    "agent_no_retry": _run_agent_no_retry,
    "agent_offline": _run_agent_offline,
}


def _reset_agent_sessions() -> None:
    try:
        from agent.pipeline import _SESSIONS

        _SESSIONS.clear()
    except Exception:
        pass


def _build_failure_analysis(df: pd.DataFrame, raw_logs: list[dict[str, Any]]) -> str:
    lines = ["# Schedule Benchmark Failure Analysis\n"]
    # Summarize failure categories per runner
    rows = []
    for rname, grp in df.groupby("runner", sort=False):
        s1_fail = grp[(grp["stage"] == "1_initial") & (~grp["valid"])]
        s2_norm_fail = grp[
            (grp["stage"] == "2_reroster")
            & (grp["scenario"] != "infeasible_shortage")
            & (~grp["valid"])
        ]
        s2_inf = grp[(grp["stage"] == "2_reroster") & (grp["scenario"] == "infeasible_shortage")]
        inf_miss = s2_inf[s2_inf["status"] != "infeasible"]
        parse_miss = grp[grp["parse_exact_rate"].notna() & (grp["parse_exact_rate"] < 1.0)]
        rows.append(
            {
                "Runner": rname,
                "S1 Invalid": len(s1_fail),
                "S2 Normal Invalid": len(s2_norm_fail),
                "Infeasible Missed": len(inf_miss),
                "NL Parse < 1.0": len(parse_miss),
                "Timeouts/Errors": int(grp["status"].isin(["timeout", "error"]).sum()),
            }
        )
    lines.append(pd.DataFrame(rows).to_markdown(index=False))

    lines.append("\n\n## Sample Failure Details\n")
    shown = 0
    for item in raw_logs:
        if item["runner"] in {"oracle", "oracle_gurobi"}:
            continue
        for st_key in ("stage1", "stage2"):
            st_data = item.get(st_key)
            if not st_data:
                continue
            ev = st_data["eval"]
            res = st_data["result"]
            is_inf = item["scenario"] == "infeasible_shortage" and st_key == "stage2"
            failed = (res["status"] != "infeasible") if is_inf else (not ev["valid"])
            if failed:
                errs = [e.get("code") for e in (ev.get("hard_errors") or [])[:5]]
                lines.append(
                    f"- **{item['runner']}** | `{item['instance']}` / `{item['scenario']}` (seed={item['seed']}) "
                    f"[{st_key}]: status=`{res['status']}`, valid=`{ev['valid']}`, "
                    f"hard_errors=`{errs}`, msg={res.get('message', '')[:120]!r}"
                )
                shown += 1
                if shown >= 20:
                    break
        if shown >= 20:
            break
    if shown == 0:
        lines.append("- No failures recorded for evaluated non-oracle runners.\n")
    lines.append("")
    return "\n".join(lines)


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

    oracle_stage1_cache: dict[str, tuple[Optional[float], Optional[list[dict[str, Any]]]]] = {}
    oracle_stage2_cache: dict[tuple[str, str, int], Optional[float]] = {}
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

                # Ensure Stage 1 and Stage 2 Oracle baselines exist for Optimality Gap calculation
                if inst_id not in oracle_stage1_cache and "oracle" not in runner_names:
                    obs1_tmp = get_observation(case, inst["start_date"])
                    res1_tmp = _run_oracle_cpsat(obs1_tmp, init_gold, time_limit_sec)
                    ev1_tmp = evaluate_roster(res1_tmp.roster, inst, expected_requests=init_gold)
                    oracle_stage1_cache[inst_id] = (ev1_tmp.get("soft_total"), res1_tmp.roster)
                    stage1_cache[("oracle", inst_id)] = (res1_tmp, ev1_tmp, None)

                for rname in runner_names:
                    if rname.startswith("agent"):
                        _reset_agent_sessions()
                    runner = _load_agent_runner() if rname == "agent" else RUNNERS[rname]

                    # ---- Stage 1: Initial Planning (2027-02-01) ----
                    cache_key = (rname, inst_id)
                    if rname in DETERMINISTIC_STAGE1_RUNNERS and cache_key in stage1_cache:
                        res1, ev1, parse1 = stage1_cache[cache_key]
                    else:
                        obs1 = get_observation(case, inst["start_date"])
                        res1 = runner(
                            obs1,
                            init_gold if rname in {"oracle", "oracle_gurobi"} else None,
                            time_limit_sec,
                        )
                        oracle_ref1 = oracle_stage1_cache.get(inst_id, (None, None))[0]
                        ev1 = evaluate_roster(
                            res1.roster,
                            inst,
                            expected_requests=init_gold,
                            oracle_obj=oracle_ref1,
                        )
                        parse1 = (
                            evaluate_parsed_requests(res1.parsed_requests, init_gold)
                            if rname not in {"oracle", "oracle_gurobi"}
                            else None
                        )
                        if rname == "oracle" and inst_id not in oracle_stage1_cache:
                            oracle_stage1_cache[inst_id] = (ev1.get("soft_total"), res1.roster)
                            ev1["optimality_gap_pct"] = 0.0 if ev1.get("valid") else None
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
                            "cost_usd": res1.estimated_cost_usd,
                        }
                    )

                    # ---- Stage 2: Rerostering on event_date ----
                    res2: Optional[StageResult] = None
                    ev2: Optional[dict[str, Any]] = None
                    parse2: Optional[dict[str, Any]] = None

                    if res1.roster is not None and event_date is not None:
                        s2_key = (inst_id, sc_id, seed)
                        if s2_key not in oracle_stage2_cache and rname != "oracle" and sc_id != "infeasible_shortage":
                            base_or_r = oracle_stage1_cache.get(inst_id, (None, None))[1]
                            if base_or_r is not None:
                                obs2_tmp = get_observation(case, event_date, base_or_r)
                                res2_tmp = _run_oracle_cpsat(obs2_tmp, expected_so_far, time_limit_sec)
                                ev2_tmp = evaluate_roster(
                                    res2_tmp.roster,
                                    inst,
                                    previous_roster=base_or_r,
                                    as_of=event_date,
                                    expected_requests=expected_so_far,
                                )
                                oracle_stage2_cache[s2_key] = ev2_tmp.get("soft_total")

                        obs2 = get_observation(case, event_date, res1.roster)
                        res2 = runner(
                            obs2,
                            expected_so_far if rname in {"oracle", "oracle_gurobi"} else None,
                            time_limit_sec,
                        )
                        oracle_ref2 = oracle_stage2_cache.get(s2_key)
                        ev2 = evaluate_roster(
                            res2.roster,
                            inst,
                            previous_roster=res1.roster,
                            as_of=event_date,
                            expected_requests=expected_so_far,
                            oracle_obj=oracle_ref2,
                        )
                        if rname == "oracle" and s2_key not in oracle_stage2_cache:
                            oracle_stage2_cache[s2_key] = ev2.get("soft_total")
                            if ev2.get("valid"):
                                ev2["optimality_gap_pct"] = 0.0
                        parse2 = (
                            evaluate_parsed_requests(res2.parsed_requests, expected_so_far)
                            if rname not in {"oracle", "oracle_gurobi"}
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
                                "cost_usd": res2.estimated_cost_usd,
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
        (RESULTS_DIR / "failure_analysis.md").write_text(
            _build_failure_analysis(df, raw_logs), encoding="utf-8"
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
                "S1 Avg Soft": f"{s1['soft_total'].dropna().mean():.1f}" if s1["soft_total"].notna().any() else "-",
                "S1 Gap %": f"{s1['gap_pct'].dropna().mean():.2f}%" if s1["gap_pct"].notna().any() else "-",
                "S2 Normal Valid": f"{int(s2_norm['valid'].sum())}/{len(s2_norm)}",
                "S2 Avg Soft": f"{s2_norm['soft_total'].dropna().mean():.1f}" if s2_norm["soft_total"].notna().any() else "-",
                "S2 Avg Changes": f"{s2_norm['changes'].dropna().mean():.1f}" if s2_norm["changes"].notna().any() else "-",
                "S2 Infeasible": f"{inf_detected}/{len(s2_inf)}",
                "Parse Exact": f"{grp['parse_exact_rate'].dropna().mean():.3f}" if grp["parse_exact_rate"].notna().any() else "-",
                "Avg Time (s)": f"{grp['elapsed_sec'].mean():.3f}",
                "Avg Tokens": f"{grp['tokens'].mean():.0f}",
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
                "S1 Avg Soft": f"{s1['soft_total'].dropna().mean():.1f}" if s1["soft_total"].notna().any() else "-",
                "S2 Normal Valid": f"{int(s2_norm['valid'].sum())}/{len(s2_norm)}",
                "S2 Avg Changes": f"{s2_norm['changes'].dropna().mean():.1f}" if s2_norm["changes"].notna().any() else "-",
                "S2 Infeasible": f"{int((s2_inf['status'] == 'infeasible').sum())}/{len(s2_inf)}",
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
        "gap_pct",
        "changes",
        "parse_exact_rate",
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
        default=["oracle", "agent_offline", "greedy"],
        choices=[
            "oracle",
            "oracle_gurobi",
            "greedy",
            "llm_only",
            "agent",
            "agent_no_rag",
            "agent_no_retry",
            "agent_offline",
        ],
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
