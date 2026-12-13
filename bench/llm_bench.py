"""Compare LLM backends on the Axis 2 NL4OPT benchmark (e.g., gpt-6-luna vs gpt-4o-mini)."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv

from bench.nl4opt_bench import OUTPUTS_DIR, RESULTS_DIR, run_nl4opt_benchmark


def _mean_str(series: pd.Series, decimals: int = 3) -> str:
    valid = series.dropna()
    return f"{valid.mean():.{decimals}f}" if len(valid) else "-"


def _bool_ratio_str(series: pd.Series) -> str:
    valid = series.dropna()
    if not len(valid):
        return "-"
    ok = int(valid.astype(bool).sum())
    tot = len(valid)
    return f"{ok}/{tot} ({ok / tot * 100:.1f}%)"


def build_llm_comparison_markdown(df: pd.DataFrame) -> str:
    lines = ["# Axis 2 Extension: LLM Model Comparison (NL4OPT Benchmark)\n", "## Aggregate by LLM Model\n"]
    agg_rows: list[dict[str, Any]] = []
    for model_name, grp in df.groupby("llm_model", sort=False):
        ext = grp[grp["category"] == "extraction"]
        form = grp[grp["category"] == "formulation"]
        comp = grp[grp["category"] == "compound"]
        non_guard = grp[grp["category"] != "guardrail"]
        agg_rows.append(
            {
                "LLM Model": model_name,
                "Cases": len(grp),
                "Extraction F1": _mean_str(ext["req_f1"]),
                "Formulation Decl Acc": _mean_str(form["declaration_acc"]),
                "Compound Decl Acc": _mean_str(comp["declaration_acc"]),
                "Quote Grounding": _mean_str(non_guard["quote_grounding"]),
                "Exec Valid": _bool_ratio_str(grp["exec_valid"]),
                "Guardrail OK": _bool_ratio_str(grp["guardrail_ok"]),
                "Avg Tokens": f"{grp['tokens'].dropna().mean():.0f}" if grp["tokens"].notna().any() else "-",
            }
        )
    lines.append(pd.DataFrame(agg_rows).to_markdown(index=False))

    lines.append("\n\n## Aggregate by Model & Category\n")
    cat_rows: list[dict[str, Any]] = []
    for (model_name, cat), grp in df.groupby(["llm_model", "category"], sort=False):
        cat_rows.append(
            {
                "LLM Model": model_name,
                "Category": cat,
                "Cases": len(grp),
                "Req F1": _mean_str(grp["req_f1"]),
                "Declaration Acc": _mean_str(grp["declaration_acc"]),
                "Quote Grounding": _mean_str(grp["quote_grounding"]),
                "Exec Valid": _bool_ratio_str(grp["exec_valid"]),
                "Guardrail OK": _bool_ratio_str(grp["guardrail_ok"]),
                "Avg Tokens": f"{grp['tokens'].dropna().mean():.0f}" if grp["tokens"].notna().any() else "-",
            }
        )
    lines.append(pd.DataFrame(cat_rows).to_markdown(index=False))

    lines.append("\n\n## Per-Case Results\n")
    cols = [
        "llm_model",
        "id",
        "category",
        "problem",
        "status",
        "req_f1",
        "declaration_acc",
        "quote_grounding",
        "exec_valid",
        "guardrail_ok",
        "tokens",
    ]
    lines.append(df[cols].to_markdown(index=False))
    lines.append("")
    return "\n".join(lines)


def run_llm_comparison(
    models: list[str] | None = None,
    *,
    time_limit_sec: float = 30.0,
    reuse_existing: bool = True,
    save_results: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    models = models or ["gpt-6-luna", "gemini-3.1-flash-lite", "gpt-4o-mini"]
    env_path = Path(__file__).resolve().parents[1] / ".env"
    load_dotenv(env_path)

    cached_cmp: pd.DataFrame | None = None
    cmp_csv = RESULTS_DIR / "llm_comparison.csv"
    if reuse_existing and cmp_csv.exists():
        tmp = pd.read_csv(cmp_csv)
        if not tmp.empty and "llm_model" in tmp.columns:
            cached_cmp = tmp

    frames: list[pd.DataFrame] = []
    raw_by_model: dict[str, Any] = {}

    for model_name in models:
        if reuse_existing and cached_cmp is not None:
            sub = cached_cmp[cached_cmp["llm_model"] == model_name].copy()
            if not sub.empty:
                frames.append(sub)
                raw_by_model[model_name] = {"reused_from": str(cmp_csv), "count": len(sub)}
                continue

        cached_csv = RESULTS_DIR / "nl4opt_summary.csv"
        if reuse_existing and model_name == "gpt-6-luna" and cached_csv.exists():
            df_cached = pd.read_csv(cached_csv)
            if not df_cached.empty and (df_cached["mode"] == "live").all():
                df_cached = df_cached.copy()
                df_cached.insert(0, "llm_model", model_name)
                frames.append(df_cached)
                raw_by_model[model_name] = {"reused_from": str(cached_csv), "count": len(df_cached)}
                continue

        prev_model = os.environ.get("LLM_MODEL")
        prev_provider = os.environ.get("LLM_PROVIDER")
        os.environ["LLM_MODEL"] = model_name
        os.environ["LLM_PROVIDER"] = "google_genai" if model_name.startswith(("gemini-", "gemma-")) else "openai"
        try:
            df_m, logs_m = run_nl4opt_benchmark(
                mode="live",
                use_rag=True,
                time_limit_sec=time_limit_sec,
                save_results=False,
            )
        finally:
            if prev_model is None:
                os.environ.pop("LLM_MODEL", None)
            else:
                os.environ["LLM_MODEL"] = prev_model
            if prev_provider is None:
                os.environ.pop("LLM_PROVIDER", None)
            else:
                os.environ["LLM_PROVIDER"] = prev_provider

        df_m = df_m.copy()
        df_m.insert(0, "llm_model", model_name)
        frames.append(df_m)
        raw_by_model[model_name] = logs_m

    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    (OUTPUTS_DIR / f"llm_comparison_{ts}.json").write_text(
        json.dumps(raw_by_model, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if save_results and not df.empty:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(RESULTS_DIR / "llm_comparison.csv", index=False, encoding="utf-8-sig")
        (RESULTS_DIR / "llm_comparison.md").write_text(
            build_llm_comparison_markdown(df), encoding="utf-8"
        )

    return df, raw_by_model


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare LLM backends on Axis 2 NL4OPT benchmark.")
    parser.add_argument("--models", nargs="+", default=["gpt-6-luna", "gemini-3.1-flash-lite", "gpt-4o-mini"])
    parser.add_argument("--time-limit", type=float, default=30.0)
    parser.add_argument("--reuse-existing", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--save-results", action="store_true")
    args = parser.parse_args()

    df, _ = run_llm_comparison(
        models=args.models,
        time_limit_sec=args.time_limit,
        reuse_existing=args.reuse_existing,
        save_results=args.save_results,
    )
    print(build_llm_comparison_markdown(df))


if __name__ == "__main__":
    main()
