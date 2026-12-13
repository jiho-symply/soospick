"""Ward-size scalability benchmark across 30n, 40n, and 50n INRC-II instances."""

from __future__ import annotations

import argparse
from typing import Any

import pandas as pd

from bench.run_bench import RESULTS_DIR, run_benchmark


def _mean_str(series: pd.Series, decimals: int = 1) -> str:
    valid = series.dropna()
    return f"{valid.mean():.{decimals}f}" if len(valid) else "-"


def build_scalability_markdown(df: pd.DataFrame) -> str:
    lines = ["# Axis 1 Extension: Ward-Size Scalability (30n vs 40n vs 50n)\n", "## Scalability Summary by Instance & Runner\n"]
    rows: list[dict[str, Any]] = []
    for (inst_id, rname), grp in df.groupby(["instance", "runner"], sort=False):
        s1_all = grp[grp["stage"] == "1_initial"]
        s1_ok = s1_all[s1_all["valid"] == True]  # noqa: E712
        s2_ss = grp[(grp["stage"] == "2_reroster") & (grp["scenario"] == "single_sick")]
        s2_inf = grp[(grp["stage"] == "2_reroster") & (grp["scenario"] == "infeasible_shortage")]
        inf_ok = int((s2_inf["status"] == "infeasible").sum()) if len(s2_inf) else 0
        rows.append(
            {
                "Instance": inst_id,
                "Runner": rname,
                "S1 Valid": f"{int(s1_all['valid'].sum())}/{len(s1_all)}",
                "S1 Avg Soft": _mean_str(s1_ok["soft_total"], 1),
                "Night Spread": _mean_str(s1_ok["night_spread"], 1) if "night_spread" in s1_ok else "-",
                "Max Consec N": _mean_str(s1_ok["max_consec_night"], 1) if "max_consec_night" in s1_ok else "-",
                "1-Day OFF": _mean_str(s1_ok["one_day_off_count"], 1) if "one_day_off_count" in s1_ok else "-",
                "S2 Single Sick Valid": f"{int(s2_ss['valid'].sum())}/{len(s2_ss)}" if len(s2_ss) else "-",
                "S2 Changes": _mean_str(s2_ss["changes"], 1) if len(s2_ss) else "-",
                "S2 Infeasible": f"{inf_ok}/{len(s2_inf)}" if len(s2_inf) else "-",
                "Avg Time (s)": f"{grp['elapsed_sec'].mean():.2f}" if len(grp) else "-",
            }
        )
    lines.append(pd.DataFrame(rows).to_markdown(index=False))

    lines.append("\n\n## Per-Case Results\n")
    cols = [
        c
        for c in (
            "instance",
            "runner",
            "scenario",
            "seed",
            "stage",
            "status",
            "valid",
            "soft_total",
            "night_spread",
            "max_consec_night",
            "one_day_off_count",
            "changes",
            "parse_exact_rate",
            "elapsed_sec",
        )
        if c in df.columns
    ]
    lines.append(df[cols].to_markdown(index=False))
    lines.append("")
    return "\n".join(lines)


def run_scalability_benchmark(
    runners: list[str] | None = None,
    instances: list[str] | None = None,
    scenarios: list[str] | None = None,
    seeds: list[int] | None = None,
    *,
    time_limit_sec: float = 60.0,
    reuse_30n: bool = True,
    save_results: bool = False,
) -> pd.DataFrame:
    runners = runners or ["oracle", "agent", "agent_no_rag", "greedy"]
    instances = instances or ["inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"]
    scenarios = scenarios or ["single_sick", "infeasible_shortage"]
    seeds = seeds or [42]

    frames: list[pd.DataFrame] = []
    to_run = list(instances)

    cached_csv = RESULTS_DIR / "inrc2_summary.csv"
    if reuse_30n and "inrc2_30n_28d" in to_run and cached_csv.exists():
        df30 = pd.read_csv(cached_csv)
        sub30 = df30[
            (df30["instance"] == "inrc2_30n_28d")
            & (df30["runner"].isin(runners))
            & (df30["scenario"].isin(scenarios))
            & (df30["seed"].isin(seeds))
        ].copy()
        if not sub30.empty:
            frames.append(sub30)
            to_run.remove("inrc2_30n_28d")

    if to_run:
        df_new, _ = run_benchmark(
            runner_names=runners,
            instances=to_run,
            scenarios=scenarios,
            seeds=seeds,
            time_limit_sec=time_limit_sec,
            save_results=False,
        )
        frames.append(df_new)

    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not df.empty:
        inst_order = {name: idx for idx, name in enumerate(instances)}
        run_order = {name: idx for idx, name in enumerate(runners)}
        df["_io"] = df["instance"].map(lambda x: inst_order.get(x, 99))
        df["_ro"] = df["runner"].map(lambda x: run_order.get(x, 99))
        df = df.sort_values(["_io", "scenario", "seed", "_ro", "stage"]).drop(columns=["_io", "_ro"]).reset_index(drop=True)

    if save_results and not df.empty:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(RESULTS_DIR / "scalability_summary.csv", index=False, encoding="utf-8-sig")
        (RESULTS_DIR / "scalability_summary.md").write_text(
            build_scalability_markdown(df), encoding="utf-8"
        )
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ward-size scalability benchmark (30n/40n/50n).")
    parser.add_argument("--runners", nargs="+", default=["oracle", "agent", "agent_no_rag", "greedy"])
    parser.add_argument("--instances", nargs="+", default=["inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"])
    parser.add_argument("--scenarios", nargs="+", default=["single_sick", "infeasible_shortage"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[42])
    parser.add_argument("--time-limit", type=float, default=60.0)
    parser.add_argument("--reuse-30n", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--save-results", action="store_true")
    args = parser.parse_args()

    df = run_scalability_benchmark(
        runners=args.runners,
        instances=args.instances,
        scenarios=args.scenarios,
        seeds=args.seeds,
        time_limit_sec=args.time_limit,
        reuse_30n=args.reuse_30n,
        save_results=args.save_results,
    )
    print(build_scalability_markdown(df))


if __name__ == "__main__":
    main()
