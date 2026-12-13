"""Generate publication-ready matplotlib charts and a unified benchmark report."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BENCH_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BENCH_DIR / "results"
FIGURES_DIR = RESULTS_DIR / "figures"


def _read_csv_if_exists(name: str) -> Optional[pd.DataFrame]:
    p = RESULTS_DIR / name
    return pd.read_csv(p) if p.exists() else None


def plot_schedule_comparison(df: pd.DataFrame, out_path: Path) -> None:
    runners = list(df["runner"].unique())
    s1_valid_pct, s2_valid_pct, s1_soft, s2_soft = [], [], [], []
    for r in runners:
        g = df[df["runner"] == r]
        s1 = g[g["stage"] == "1_initial"]
        s2n = g[(g["stage"] == "2_reroster") & (g["scenario"] != "infeasible_shortage")]
        s1_valid_pct.append(100.0 * s1["valid"].mean() if len(s1) else 0.0)
        s2_valid_pct.append(100.0 * s2n["valid"].mean() if len(s2n) else 0.0)
        s1_soft.append(float(s1["soft_total"].dropna().mean()) if s1["soft_total"].notna().any() else 0.0)
        s2_soft.append(float(s2n["soft_total"].dropna().mean()) if s2n["soft_total"].notna().any() else 0.0)

    x = range(len(runners))
    w = 0.35
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].bar([i - w / 2 for i in x], s1_valid_pct, width=w, label="Stage 1 (Initial)")
    axes[0].bar([i + w / 2 for i in x], s2_valid_pct, width=w, label="Stage 2 (Reroster)")
    axes[0].set_xticks(list(x))
    axes[0].set_xticklabels(runners, rotation=15)
    axes[0].set_ylim(0, 110)
    axes[0].set_ylabel("Hard Validity (%)")
    axes[0].set_title("Schedule Feasibility Rate")
    axes[0].legend()

    axes[1].bar([i - w / 2 for i in x], s1_soft, width=w, label="Stage 1 Avg Soft")
    axes[1].bar([i + w / 2 for i in x], s2_soft, width=w, label="Stage 2 Avg Soft")
    axes[1].set_xticks(list(x))
    axes[1].set_xticklabels(runners, rotation=15)
    axes[1].set_ylabel("INRC-II Soft Penalty (Lower is Better)")
    axes[1].set_title("Schedule Soft Objective Cost")
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_solver_comparison(df: pd.DataFrame, out_path: Path) -> None:
    sub = df[df["soft_total"].notna()].copy()
    if sub.empty:
        return
    instances = list(sub["instance"].unique())
    solvers = list(sub["solver"].unique())
    x = range(len(instances))
    w = 0.35

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for idx, sname in enumerate(solvers):
        g = sub[sub["solver"] == sname].set_index("instance").reindex(instances)
        offset = (idx - (len(solvers) - 1) / 2) * w
        axes[0].bar([i + offset for i in x], g["soft_total"].fillna(0), width=w, label=sname)
        axes[1].bar([i + offset for i in x], g["solve_sec"].fillna(0), width=w, label=sname)

    for ax in axes:
        ax.set_xticks(list(x))
        ax.set_xticklabels(instances)
        ax.legend()
    axes[0].set_ylabel("Soft Penalty (Lower is Better)")
    axes[0].set_title("Solver Backend Quality (S1-S7)")
    axes[1].set_ylabel("Solve Time (s)")
    axes[1].set_title("Solver Backend Runtime")

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_tradeoff_scatter(df: pd.DataFrame, out_path: Path) -> None:
    sub = df[df["soft_total"].notna()].copy()
    if sub.empty:
        return
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    for rname, g in sub.groupby("runner", sort=False):
        ax.scatter(
            g["elapsed_sec"],
            g["soft_total"],
            label=f"{rname} (n={len(g)})",
            alpha=0.8,
            s=55,
        )
    ax.set_xlabel("Elapsed Time (s)")
    ax.set_ylabel("INRC-II Soft Penalty (Lower is Better)")
    ax.set_title("Cost vs Runtime Trade-off")
    ax.legend()
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_rag_retrieval(df_a: pd.DataFrame, out_path: Path) -> None:
    sub = df_a[df_a["stage"] == "context_multi"].copy()
    if sub.empty:
        sub = df_a[df_a["stage"] == "retrieval_only"].copy()
    if sub.empty:
        return
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for method, g in sub.groupby("method", sort=False):
        g = g.sort_values("k")
        ax.plot(g["k"], g["hit"], marker="o", label=f"{method} Hit@k")
        ax.plot(g["k"], g["evidence_recall"], marker="s", linestyle="--", label=f"{method} Recall@k")
        ax.plot(g["k"], g["mrr"], marker="^", linestyle=":", label=f"{method} MRR")
    ax.set_xlabel("Top-k")
    ax.set_ylabel("Score (0.0 - 1.0)")
    ax.set_ylim(0, 1.08)
    ax.set_title("RAG Retrieval Performance (context_multi)")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_rag_policy_filtering(df_v4: pd.DataFrame, out_path: Path) -> None:
    sub = df_v4[df_v4["track"] == "policy"].copy()
    if sub.empty:
        return
    conds = ["unfiltered", "hospital_rule_only", "scoped"]
    sub = sub[sub["condition"].isin(conds)]
    if sub.empty:
        return

    ks = sorted(sub["k"].unique())
    x = range(len(ks))
    w = 0.25
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for idx, cond in enumerate(conds):
        g = sub[sub["condition"] == cond].set_index("k").reindex(ks)
        offset = (idx - 1) * w
        axes[0].bar([i + offset for i in x], g["recall"].fillna(0) * 100.0, width=w, label=cond)
        axes[1].bar([i + offset for i in x], g["inadmissible"].fillna(0) * 100.0, width=w, label=cond)

    for ax in axes:
        ax.set_xticks(list(x))
        ax.set_xticklabels([f"k={k}" for k in ks])
        ax.set_ylim(0, 110)
        ax.legend()
    axes[0].set_ylabel("Policy Recall (%)")
    axes[0].set_title("Hospital Policy Retrieval Recall")
    axes[1].set_ylabel("Inadmissible Contamination (%)")
    axes[1].set_title("Ineligible / Expired Policy Contamination (Lower is Better)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def build_unified_report() -> Path:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    sections = ["# soospick Unified 3-Axis Benchmark Report\n"]

    df_sched = _read_csv_if_exists("inrc2_summary.csv")
    if df_sched is not None and not df_sched.empty:
        plot_schedule_comparison(df_sched, FIGURES_DIR / "schedule_comparison.png")
        plot_tradeoff_scatter(df_sched, FIGURES_DIR / "tradeoff_scatter.png")
        md_sched = (RESULTS_DIR / "inrc2_summary.md").read_text(encoding="utf-8")
        sections.append("## Axis 1: Schedule Quality & Rerostering\n")
        sections.append(md_sched)
        sections.append("\n![Schedule Comparison](figures/schedule_comparison.png)\n")
        sections.append("![Tradeoff Scatter](figures/tradeoff_scatter.png)\n")

    df_solver = _read_csv_if_exists("solver_comparison.csv")
    if df_solver is not None and not df_solver.empty:
        plot_solver_comparison(df_solver, FIGURES_DIR / "solver_comparison.png")
        sections.append("\n## Solver Backend Comparison\n")
        sections.append((RESULTS_DIR / "solver_comparison.md").read_text(encoding="utf-8"))
        sections.append("\n![Solver Comparison](figures/solver_comparison.png)\n")

    df_nl = _read_csv_if_exists("nl4opt_summary.csv")
    if df_nl is not None and not df_nl.empty:
        sections.append("\n## Axis 2: NL4OPT Formulation Benchmark\n")
        sections.append((RESULTS_DIR / "nl4opt_summary.md").read_text(encoding="utf-8"))

    df_rag_a = _read_csv_if_exists("rag_standalone.csv")
    if df_rag_a is not None and not df_rag_a.empty:
        plot_rag_retrieval(df_rag_a, FIGURES_DIR / "rag_retrieval.png")
        sections.append("\n## Axis 3: RAG Retrieval & E2E Grounding\n")
        sections.append((RESULTS_DIR / "rag_summary.md").read_text(encoding="utf-8"))
        sections.append("\n![RAG Retrieval](figures/rag_retrieval.png)\n")
        df_rag_v4 = _read_csv_if_exists("rag_v4_policy.csv")
        if df_rag_v4 is not None and not df_rag_v4.empty:
            plot_rag_policy_filtering(df_rag_v4, FIGURES_DIR / "rag_policy_filtering.png")
            sections.append("![RAG Policy Filtering](figures/rag_policy_filtering.png)\n")

    fail_p = RESULTS_DIR / "failure_analysis.md"
    if fail_p.exists():
        sections.append("\n## Failure Analysis\n")
        sections.append(fail_p.read_text(encoding="utf-8"))

    out_report = RESULTS_DIR / "ALL_BENCHMARKS_REPORT.md"
    out_report.write_text("\n".join(sections), encoding="utf-8")
    return out_report


def main() -> None:
    report_path = build_unified_report()
    print(f"Generated unified report: {report_path}")
    figs = sorted(p.name for p in FIGURES_DIR.glob("*.png"))
    print(f"Generated figures ({len(figs)}): {figs}")


if __name__ == "__main__":
    main()
