"""Axis 3: RAG standalone retrieval + End-to-End Agent grounding benchmark."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from bench.live_llm import use_live_llm
from bench.oracle_cpsat import solve_inrc2_oracle
from data import generate_scenario, get_observation, load_expectations, load_instance
from rag.evaluate_policy_coverage import run as run_policy_coverage
from rag.evaluate_v4 import read_cases as read_v4_cases, retrieval_rows as v4_retrieval_rows, summarize as summarize_v4
from rag.evaluate_v3 import evaluate_setting, load_questions, summarize
from rag.policies import PolicyIndex
from rag.retriever import DEFAULT_MODEL, _default_index, get_core_rules

BENCH_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BENCH_DIR / "results"
OUTPUTS_DIR = BENCH_DIR.parent / "outputs"
RAG_QUESTIONS_PATH = BENCH_DIR.parent / "rag" / "evaluation_queries_v3.json"

# Gold chunks specified in rag/AGENT_INTEGRATION_V3.md
SCENARIO_GOLD_CHUNKS: dict[str, set[str]] = {
    "single_sick": {"NRRP-01", "NRRP-07"},
    "advance_notice": {"NRRP-09", "NRRP-02"},
    "compound_disruption": {"REQ-06", "NRRP-10", "NRRP-04"},
    "infeasible_shortage": {"NRRP-11", "NRRP-06"},
}


def score_agent_grounding(
    knowledge_ids: list[str],
    cited_evidence: list[str],
    gold_chunks: set[str],
    core_ids: set[str],
) -> dict[str, Any]:
    """Score End-to-End Agent RAG context recall, core coverage, and citation faithfulness."""
    retrieved = set(knowledge_ids)
    cited = [str(x) for x in (cited_evidence or []) if str(x).strip()]

    ctx_recall = len(retrieved & gold_chunks) / len(gold_chunks) if gold_chunks else 1.0
    core_cov = len(retrieved & core_ids) / len(core_ids) if core_ids else 1.0

    if not cited:
        faithfulness = 1.0
        hallucination = 0.0
    else:
        faithful_cnt = sum(1 for eid in cited if eid in retrieved)
        faithfulness = faithful_cnt / len(cited)
        hallucination = 1.0 - faithfulness

    return {
        "retrieved_count": len(retrieved),
        "gold_hits": sorted(retrieved & gold_chunks),
        "scenario_context_recall": round(ctx_recall, 4),
        "core_rule_coverage": round(core_cov, 4),
        "cited_count": len(cited),
        "citation_faithfulness": round(faithfulness, 4),
        "citation_hallucination_rate": round(hallucination, 4),
    }


def run_level_a_standalone(
    methods: list[str],
    k_values: list[int],
) -> pd.DataFrame:
    """Level A: Standalone retrieval + context build using rag/evaluation_queries_v3.json."""
    rows: list[dict[str, Any]] = []
    for method in methods:
        idx = _default_index(method, DEFAULT_MODEL)
        questions = load_questions(RAG_QUESTIONS_PATH, idx)
        for k in k_values:
            raw_rows = evaluate_setting(idx, method, DEFAULT_MODEL, k, questions)
            for stage in ("retrieval_only", "context_single", "context_multi"):
                sub = [r for r in raw_rows if r["stage"] == stage]
                s = summarize(sub)
                rows.append(
                    {
                        "method": method,
                        "k": k,
                        "stage": stage,
                        "questions": s["questions"],
                        "grounded": s["grounded"],
                        "hit": round(s["hit"], 4) if s["hit"] is not None else None,
                        "evidence_recall": round(s["evidence_recall"], 4) if s["evidence_recall"] is not None else None,
                        "mrr": round(s["mrr"], 4) if s["mrr"] is not None else None,
                        "precision": round(s["precision"], 4) if s["precision"] is not None else None,
                        "all_required": round(s["all_required"], 4) if s["all_required"] is not None else None,
                        "ungrounded_no_cand": round(s["ungrounded_no_candidate_rate"], 4)
                        if s["ungrounded_no_candidate_rate"] is not None
                        else None,
                        "mean_retrieval_ms": round(s["mean_retrieval_ms"], 2)
                        if s["mean_retrieval_ms"] is not None
                        else None,
                    }
                )
    return pd.DataFrame(rows)


def run_level_b_e2e(
    *,
    mode: str = "offline",
    time_limit_sec: float = 60.0,
) -> pd.DataFrame:
    """Level B: End-to-End Agent scenario context recall & citation faithfulness."""
    from agent.llm import set_llm
    from agent.pipeline import _SESSIONS, _bench_app, initial_state
    from agent.tests.fakes import RuleLLM

    inst = load_instance("inrc2_30n_28d")
    base_sc = generate_scenario("inrc2_30n_28d", "single_sick", seed=42)
    base_gold = load_expectations(base_sc)["initial_requests"]
    base_res = solve_inrc2_oracle(inst, requests=base_gold, solver_name="cpsat", time_limit_sec=time_limit_sec)
    base_roster = base_res.roster

    app = _bench_app()
    core_reroster_ids = {r["id"] for r in get_core_rules(mode="rerostering")}
    rows: list[dict[str, Any]] = []

    if mode == "offline":
        set_llm(RuleLLM())

    ctx = use_live_llm() if mode == "live" else None
    try:
        if ctx is not None:
            ctx.__enter__()
        for sc_id, gold_chunks in SCENARIO_GOLD_CHUNKS.items():
            _SESSIONS.clear()
            sc = generate_scenario("inrc2_30n_28d", sc_id, seed=42)
            ev_date = sc["events"][0]["announced_on"]
            obs = get_observation(sc, ev_date, base_roster)
            state = initial_state(obs, mode="bench", use_rag=True, max_retries=2, time_limit=time_limit_sec)
            try:
                out = app.invoke(state, {"recursion_limit": 60})
            except Exception as exc:
                out = {"status": "error", "knowledge_ids": [], "spec": {}, "message": str(exc)}

            k_ids = list(out.get("knowledge_ids") or [])
            cited = list((out.get("spec") or {}).get("evidence") or [])
            g = score_agent_grounding(k_ids, cited, gold_chunks, core_reroster_ids)
            rows.append(
                {
                    "scenario": sc_id,
                    "mode": mode,
                    "agent_status": out.get("status"),
                    "gold_chunks": "|".join(sorted(gold_chunks)),
                    "gold_hits": "|".join(g["gold_hits"]),
                    "retrieved_count": g["retrieved_count"],
                    "scenario_context_recall": g["scenario_context_recall"],
                    "core_rule_coverage": g["core_rule_coverage"],
                    "cited_count": g["cited_count"],
                    "citation_faithfulness": g["citation_faithfulness"],
                    "citation_hallucination_rate": g["citation_hallucination_rate"],
                }
            )
    finally:
        if ctx is not None:
            ctx.__exit__(None, None, None)
        if mode == "offline":
            set_llm(None)

    return pd.DataFrame(rows)


def build_rag_markdown(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    df_v4: pd.DataFrame | None = None,
    df_cov: pd.DataFrame | None = None,
) -> str:
    lines = [
        "# Axis 3: RAG Retrieval & End-to-End Grounding Benchmark\n",
        "## Level A: Standalone Retrieval & Context (`rag/evaluation_queries_v3.json`)\n",
        df_a.to_markdown(index=False),
        "\n\n## Level B: End-to-End Agent RAG Grounding (`inrc2_30n_28d`, seed=42)\n",
        df_b.to_markdown(index=False),
    ]
    if df_v4 is not None and not df_v4.empty:
        lines.append("\n\n## Level C1: RAG v4 Natural-Language & Scoped Hospital Policy Retrieval (`rag/evaluation_queries_v4.json`)\n")
        lines.append(df_v4.to_markdown(index=False))
    if df_cov is not None and not df_cov.empty:
        lines.append("\n\n## Level C2: Temporary Hospital Policy Schedule Impact Replay (`rag/evaluate_policy_coverage.py`)\n")
        lines.append(df_cov.to_markdown(index=False))
    lines.append("")
    return "\n".join(lines)


def run_level_c_v4_policies() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Level C: v4 natural-language + scoped hospital policy retrieval and schedule impact."""
    p_idx = PolicyIndex()
    v4_cases = read_v4_cases()
    raw_rows = list(v4_retrieval_rows(v4_cases, p_idx))
    v4_summary = summarize_v4(raw_rows)

    v4_rows: list[dict[str, Any]] = []
    for grp in sorted(v4_summary, key=lambda g: (g["track"], g["condition"], g["k"])):
        m = grp["metrics"]
        v4_rows.append(
            {
                "track": grp["track"],
                "condition": grp["condition"],
                "k": grp["k"],
                "cases": grp["cases"],
                "recall": round(m["recall"]["mean"], 4) if "recall" in m else None,
                "all_evidence": round(m["all_evidence"]["mean"], 4) if "all_evidence" in m else None,
                "inadmissible": round(m["inadmissible"]["mean"], 4) if "inadmissible" in m else None,
                "abstention_no_ev": round(m["abstention_when_no_evidence"]["mean"], 4)
                if "abstention_when_no_evidence" in m
                else None,
                "context_chars": round(m["context_chars"]["mean"], 1) if "context_chars" in m else None,
            }
        )
    df_v4 = pd.DataFrame(v4_rows)

    cov_rows: list[dict[str, Any]] = []
    try:
        cov_res = run_policy_coverage()
        for arm in cov_res.get("cases", []):
            mins = [row["minimum"] for row in arm.get("evidence", [])]
            vr = arm.get("verified_roster")
            cov_rows.append(
                {
                    "case": arm["case"],
                    "observed_on": arm["observed_on"],
                    "applied_minimum": "->".join(str(x) for x in mins),
                    "solver_status": arm["solver_status"],
                    "roster_valid": bool(vr["valid"]) if isinstance(vr, dict) else None,
                }
            )
    except ImportError:
        pass
    df_cov = pd.DataFrame(cov_rows)
    return df_v4, df_cov


def run_rag_benchmark(
    *,
    mode: str = "offline",
    methods: list[str] | None = None,
    k_values: list[int] | None = None,
    time_limit_sec: float = 60.0,
    save_results: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    methods = methods or ["sparse"]
    k_values = k_values or [1, 3, 5, 10]
    df_a = run_level_a_standalone(methods, k_values)
    df_b = run_level_b_e2e(mode=mode, time_limit_sec=time_limit_sec)
    df_v4, df_cov = run_level_c_v4_policies()

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    (OUTPUTS_DIR / f"rag_bench_{mode}_{ts}.json").write_text(
        json.dumps(
            {
                "level_a": df_a.to_dict(orient="records"),
                "level_b": df_b.to_dict(orient="records"),
                "level_c_v4": df_v4.to_dict(orient="records"),
                "level_c_coverage": df_cov.to_dict(orient="records"),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    if save_results:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        df_a.to_csv(RESULTS_DIR / "rag_standalone.csv", index=False, encoding="utf-8-sig")
        df_b.to_csv(RESULTS_DIR / "rag_e2e.csv", index=False, encoding="utf-8-sig")
        df_v4.to_csv(RESULTS_DIR / "rag_v4_policy.csv", index=False, encoding="utf-8-sig")
        df_cov.to_csv(RESULTS_DIR / "rag_policy_coverage.csv", index=False, encoding="utf-8-sig")
        (RESULTS_DIR / "rag_summary.md").write_text(
            build_rag_markdown(df_a, df_b, df_v4, df_cov), encoding="utf-8"
        )
    return df_a, df_b, df_v4, df_cov


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Axis 3 RAG retrieval & E2E grounding benchmark.")
    parser.add_argument("--mode", default="offline", choices=["offline", "live"])
    parser.add_argument("--methods", nargs="+", default=["sparse"], choices=["sparse", "dense", "hybrid"])
    parser.add_argument("--k-values", nargs="+", type=int, default=[1, 3, 5, 10])
    parser.add_argument("--time-limit", type=float, default=60.0)
    parser.add_argument("--save-results", action="store_true")
    args = parser.parse_args()

    df_a, df_b, df_v4, df_cov = run_rag_benchmark(
        mode=args.mode,
        methods=args.methods,
        k_values=args.k_values,
        time_limit_sec=args.time_limit,
        save_results=args.save_results,
    )
    print(build_rag_markdown(df_a, df_b, df_v4, df_cov))


if __name__ == "__main__":
    main()
