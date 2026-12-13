"""2-Stage INRC-II benchmark runner following `data/README_forsoochan.md` §0 & §4."""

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
from bench.live_llm import use_live_llm
from bench.oracle_cpsat import solve_gold_answer, solve_inrc2_oracle
from data import generate_scenario, get_observation, load_expectations, load_instance
from data.modeling import build_modeling_answer
from data.validation import roster_index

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
    """Independent gold-model CP-SAT Oracle using `data.modeling`."""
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
    """Independent gold-model Gurobi Oracle using `data.modeling`."""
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

    def _run(observation, gold_requests, time_limit):
        with use_live_llm():
            return run_agent(observation, gold_requests, time_limit)

    return _run


def _run_agent_no_rag(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]],
    time_limit: float,
) -> StageResult:
    from agent.pipeline import run_agent

    with use_live_llm():
        return run_agent(observation, gold_requests, time_limit, use_rag=False, max_retries=2)


def _run_agent_no_retry(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]],
    time_limit: float,
) -> StageResult:
    from agent.pipeline import run_agent

    with use_live_llm():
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
        gold_mismatch = grp[grp["eval_matches_gold"] == False]  # noqa: E712
        rows.append(
            {
                "Runner": rname,
                "S1 Invalid": len(s1_fail),
                "S2 Normal Invalid": len(s2_norm_fail),
                "Infeasible Missed": len(inf_miss),
                "NL Parse < 1.0": len(parse_miss),
                "Gold Mismatch": len(gold_mismatch),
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
    time_limit_sec: float = 60.0,
    save_results: bool = False,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    raw_logs: list[dict[str, Any]] = []

    gold_ans1_cache: dict[str, dict[str, Any]] = {}
    oracle_stage1_cache: dict[str, Optional[float]] = {}
    stage1_cache: dict[tuple[str, str], tuple[StageResult, dict[str, Any], Optional[dict[str, Any]]]] = {}

    for inst_id in instances:
        inst = load_instance(inst_id)
        if inst_id not in gold_ans1_cache:
            gold_ans1_cache[inst_id] = build_modeling_answer(inst_id)
        gold_ans1 = gold_ans1_cache[inst_id]

        for sc_id in scenarios:
            for seed in seeds:
                case = generate_scenario(inst_id, sc_id, seed)
                gold = load_expectations(case)
                init_gold = gold["initial_requests"]
                event_date = case["events"][0]["announced_on"] if case["events"] else None

                # Event-only requests for data.modeling.build_modeling_answer(additional_requests=...)
                event_only_gold: list[dict[str, Any]] = []
                if event_date:
                    for ev_item in case["events"]:
                        if ev_item["announced_on"] <= event_date:
                            event_only_gold.extend(gold["events"][ev_item["event_id"]]["requests"])
                expected_so_far = list(init_gold) + event_only_gold

                # Ensure Stage 1 Oracle baseline exists for Stage 1 Optimality Gap
                if inst_id not in oracle_stage1_cache and "oracle" not in runner_names:
                    res1_tmp = solve_gold_answer(gold_ans1, solver_name="cpsat", time_limit_sec=time_limit_sec)
                    ev1_tmp = evaluate_roster(
                        res1_tmp.roster,
                        inst,
                        expected_requests=init_gold,
                        gold_answer=gold_ans1,
                    )
                    oracle_stage1_cache[inst_id] = ev1_tmp.get("gold_objective")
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
                        oracle_ref1 = oracle_stage1_cache.get(inst_id)
                        ev1 = evaluate_roster(
                            res1.roster,
                            inst,
                            expected_requests=init_gold,
                            gold_answer=gold_ans1,
                            oracle_obj=oracle_ref1,
                        )
                        parse1 = (
                            evaluate_parsed_requests(res1.parsed_requests, init_gold)
                            if rname not in {"oracle", "oracle_gurobi"}
                            else None
                        )
                        if rname == "oracle" and inst_id not in oracle_stage1_cache:
                            oracle_stage1_cache[inst_id] = ev1.get("gold_objective")
                            if ev1.get("valid"):
                                ev1["optimality_gap_pct"] = 0.0
                        if rname in DETERMINISTIC_STAGE1_RUNNERS:
                            stage1_cache[cache_key] = (res1, ev1, parse1)

                    records.append(
                        {
                            "runner": rname,
                            "case_id": case["scenario_id"],
                            "modeling_case_id": gold_ans1["case_id"],
                            "formulation_version": gold_ans1["formulation_version"],
                            "instance": inst_id,
                            "scenario": sc_id,
                            "seed": seed,
                            "stage": "1_initial",
                            "as_of": inst["start_date"],
                            "status": res1.status,
                            "valid": ev1["valid"],
                            "gold_valid": ev1.get("gold_valid"),
                            "eval_matches_gold": ev1.get("evaluator_matches_gold"),
                            "hard_errors": ev1["hard_error_count"],
                            "soft_total": ev1.get("soft_total"),
                            "gold_objective": ev1.get("gold_objective"),
                            "gap_pct": ev1.get("optimality_gap_pct"),
                            "changes": None,
                            "night_std": ev1.get("night_std"),
                            "weekend_std": ev1.get("weekend_std"),
                            "night_spread": ev1.get("night_spread"),
                            "max_consec_night": ev1.get("max_consec_night"),
                            "n_1off_ed_count": ev1.get("n_1off_ed_count"),
                            "one_day_off_count": ev1.get("one_day_off_count"),
                            "parse_exact_rate": parse1["exact_match_rate"] if parse1 else None,
                            "elapsed_sec": res1.elapsed_sec,
                            "retry_count": res1.retry_count,
                            "tokens": res1.prompt_tokens + res1.completion_tokens,
                            "cost_usd": res1.estimated_cost_usd,
                        }
                    )

                    # ---- Stage 2: Rerostering on event_date (only if Stage 1 succeeded & roster is valid) ----
                    res2: Optional[StageResult] = None
                    ev2: Optional[dict[str, Any]] = None
                    parse2: Optional[dict[str, Any]] = None
                    gold_ans2: Optional[dict[str, Any]] = None

                    s1_struct_errs = []
                    if res1.roster is not None:
                        _, s1_struct_errs = roster_index(res1.roster, inst)

                    if ev1["valid"] and res1.roster is not None and not s1_struct_errs and event_date is not None:
                        gold_ans2 = build_modeling_answer(
                            inst_id,
                            additional_requests=event_only_gold or None,
                            previous_roster=res1.roster,
                            as_of=event_date,
                        )
                        obs2 = get_observation(case, event_date, res1.roster)
                        res2 = runner(
                            obs2,
                            expected_so_far if rname in {"oracle", "oracle_gurobi"} else None,
                            time_limit_sec,
                        )

                        # Same-base-roster Oracle for fair Stage 2 optimality gap
                        same_base_oracle_obj: Optional[float] = None
                        if sc_id != "infeasible_shortage":
                            if rname == "oracle":
                                ev2_tmp = evaluate_roster(
                                    res2.roster,
                                    inst,
                                    previous_roster=res1.roster,
                                    as_of=event_date,
                                    expected_requests=expected_so_far,
                                    gold_answer=gold_ans2,
                                )
                                same_base_oracle_obj = ev2_tmp.get("gold_objective")
                            elif ev1["valid"]:
                                ref2 = solve_gold_answer(
                                    gold_ans2, solver_name="cpsat", time_limit_sec=time_limit_sec
                                )
                                ev2_ref = evaluate_roster(
                                    ref2.roster,
                                    inst,
                                    previous_roster=res1.roster,
                                    as_of=event_date,
                                    expected_requests=expected_so_far,
                                    gold_answer=gold_ans2,
                                )
                                same_base_oracle_obj = ev2_ref.get("gold_objective")

                        ev2 = evaluate_roster(
                            res2.roster,
                            inst,
                            previous_roster=res1.roster,
                            as_of=event_date,
                            expected_requests=expected_so_far,
                            gold_answer=gold_ans2,
                            oracle_obj=same_base_oracle_obj,
                        )
                        if rname == "oracle" and ev2.get("valid") and sc_id != "infeasible_shortage":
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
                                "modeling_case_id": gold_ans2["case_id"],
                                "formulation_version": gold_ans2["formulation_version"],
                                "instance": inst_id,
                                "scenario": sc_id,
                                "seed": seed,
                                "stage": "2_reroster",
                                "as_of": event_date,
                                "status": res2.status,
                                "valid": ev2["valid"],
                                "gold_valid": ev2.get("gold_valid"),
                                "eval_matches_gold": ev2.get("evaluator_matches_gold"),
                                "hard_errors": ev2["hard_error_count"],
                                "soft_total": ev2.get("soft_total"),
                                "gold_objective": ev2.get("gold_objective"),
                                "gap_pct": ev2.get("optimality_gap_pct"),
                                "changes": ev2.get("changes_from_base"),
                                "night_std": ev2.get("night_std"),
                                "weekend_std": ev2.get("weekend_std"),
                                "night_spread": ev2.get("night_spread"),
                                "max_consec_night": ev2.get("max_consec_night"),
                                "n_1off_ed_count": ev2.get("n_1off_ed_count"),
                                "one_day_off_count": ev2.get("one_day_off_count"),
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
                                "modeling_case_id": gold_ans1["case_id"],
                                "formulation_version": gold_ans1["formulation_version"],
                                "result": res1.model_dump(exclude={"roster"}),
                                "eval": ev1,
                                "parse": parse1,
                            },
                            "stage2": (
                                {
                                    "modeling_case_id": gold_ans2["case_id"] if gold_ans2 else None,
                                    "formulation_version": gold_ans2["formulation_version"] if gold_ans2 else None,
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
                "S2 Avg Gold Obj": f"{s2_norm['gold_objective'].dropna().mean():.1f}" if s2_norm["gold_objective"].notna().any() else "-",
                "S2 Gap % (Same Base)": f"{s2_norm['gap_pct'].dropna().mean():.2f}%" if s2_norm["gap_pct"].notna().any() else "-",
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

    lines.append("\n\n## Realistic Schedule Quality (Stage 1 Avg)\n")
    real_rows = []
    for rname, grp in df.groupby("runner", sort=False):
        s1 = grp[(grp["stage"] == "1_initial") & (grp["valid"] == True)]  # noqa: E712
        def _fmt_mean(col: str, decimals: int = 2) -> str:
            if col not in s1.columns or not s1[col].notna().any():
                return "-"
            return f"{s1[col].dropna().mean():.{decimals}f}"
        real_rows.append(
            {
                "Runner": rname,
                "Valid S1": f"{len(s1)}/{len(grp[grp['stage'] == '1_initial'])}",
                "Night Std": _fmt_mean("night_std", 2),
                "Night Spread (Max-Min)": _fmt_mean("night_spread", 1),
                "Max Consec Night": _fmt_mean("max_consec_night", 1),
                "N->1OFF->E/D": _fmt_mean("n_1off_ed_count", 1),
                "1-Day OFF": _fmt_mean("one_day_off_count", 1),
            }
        )
    lines.append(pd.DataFrame(real_rows).to_markdown(index=False))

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
        "eval_matches_gold",
        "hard_errors",
        "soft_total",
        "gold_objective",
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
    parser.add_argument("--time-limit", type=float, default=60.0)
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
