"""Axis 2: NL4OPT-style natural-language -> optimization formulation benchmark."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from agent.spec import default_weights, quote_found
from bench.evaluator import evaluate_roster
from bench.live_llm import use_live_llm
from bench.oracle_cpsat import solve_inrc2_oracle
from data import generate_scenario, get_observation, load_expectations, load_instance

BENCH_DIR = Path(__file__).resolve().parent
CASES_PATH = BENCH_DIR / "nl4opt_cases.json"
RESULTS_DIR = BENCH_DIR / "results"
OUTPUTS_DIR = BENCH_DIR.parent / "outputs"


def _canon_req(req: dict[str, Any]) -> tuple[Any, ...]:
    return (
        req.get("kind"),
        req.get("nurse_id"),
        tuple(sorted(req.get("dates") or [])),
        tuple(sorted(req.get("shifts") or [])),
        req.get("skill"),
        req.get("delta"),
        req.get("strength"),
        req.get("target_request_id"),
    )


def score_extraction_prf1(
    predicted: Optional[list[dict[str, Any]]],
    gold: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute request-level Precision, Recall, and F1 (excluding planning_instruction)."""
    gold_items = [r for r in gold if r.get("kind") != "planning_instruction"]
    pred_items = [
        r for r in (predicted or [])
        if isinstance(r, dict) and r.get("kind") != "planning_instruction"
    ]
    if not gold_items and not pred_items:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0, "tp": 0, "fp": 0, "fn": 0}
    if not gold_items:
        return {"precision": 0.0, "recall": 1.0, "f1": 0.0, "tp": 0, "fp": len(pred_items), "fn": 0}
    if not pred_items:
        return {"precision": 1.0, "recall": 0.0, "f1": 0.0, "tp": 0, "fp": 0, "fn": len(gold_items)}

    gold_sigs = [_canon_req(r) for r in gold_items]
    pred_sigs = [_canon_req(r) for r in pred_items]
    used = [False] * len(gold_sigs)
    tp = 0
    for ps in pred_sigs:
        for gi, gs in enumerate(gold_sigs):
            if not used[gi] and ps == gs:
                used[gi] = True
                tp += 1
                break
    fp = len(pred_sigs) - tp
    fn = len(gold_sigs) - tp
    prec = tp / len(pred_sigs) if pred_sigs else 0.0
    rec = tp / len(gold_sigs) if gold_sigs else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def score_field_accuracy(
    predicted: Optional[list[dict[str, Any]]],
    gold: list[dict[str, Any]],
) -> dict[str, Optional[float]]:
    """Compute per-field extraction accuracy across non-planning_instruction requests."""
    gold_items = [r for r in gold if r.get("kind") != "planning_instruction"]
    if not gold_items:
        return {"kind_acc": None, "dates_acc": None, "shifts_acc": None, "strength_acc": None}

    pred_items = [
        r for r in (predicted or [])
        if isinstance(r, dict) and r.get("kind") != "planning_instruction"
    ]
    pred_by_id = {r["request_id"]: r for r in pred_items if r.get("request_id")}

    kind_hits, dates_hits, shifts_hits, strength_hits = [], [], [], []
    for idx, g in enumerate(gold_items):
        rid = g.get("request_id")
        p = pred_by_id.get(rid)
        if p is None and len(gold_items) == 1 and len(pred_items) == 1:
            p = pred_items[0]

        if p is None:
            kind_hits.append(0.0)
            if "dates" in g:
                dates_hits.append(0.0)
            if "shifts" in g:
                shifts_hits.append(0.0)
            if "strength" in g:
                strength_hits.append(0.0)
            continue

        kind_hits.append(1.0 if p.get("kind") == g.get("kind") else 0.0)
        if "dates" in g:
            dates_hits.append(1.0 if sorted(p.get("dates") or []) == sorted(g.get("dates") or []) else 0.0)
        if "shifts" in g:
            shifts_hits.append(1.0 if sorted(p.get("shifts") or []) == sorted(g.get("shifts") or []) else 0.0)
        if "strength" in g:
            strength_hits.append(1.0 if p.get("strength") == g.get("strength") else 0.0)

    def _avg(xs: list[float]) -> Optional[float]:
        return round(sum(xs) / len(xs), 4) if xs else None

    return {
        "kind_acc": _avg(kind_hits),
        "dates_acc": _avg(dates_hits),
        "shifts_acc": _avg(shifts_hits),
        "strength_acc": _avg(strength_hits),
    }


def score_model_spec(
    spec: Optional[dict[str, Any]],
    expected_spec: Optional[dict[str, Any]],
    instance: dict[str, Any],
    instructions: list[str],
) -> dict[str, Any]:
    """Compute NL4OPT-style declaration accuracy & quote grounding for `ModelSpec`."""
    if expected_spec is None:
        return {
            "problem_acc": None,
            "declaration_acc": None,
            "quote_grounding_rate": None,
        }
    if not spec:
        return {
            "problem_acc": 0.0,
            "declaration_acc": 0.0,
            "quote_grounding_rate": 0.0,
        }

    prob = expected_spec["problem"]
    problem_acc = 1.0 if spec.get("problem") == prob else 0.0

    # Expected vs predicted declarations: hard keys + options + weight overrides
    exp_decls: set[str] = {f"hard:{k}" for k in expected_spec.get("required_hard", [])}
    if expected_spec.get("expect_change_cap") is not None:
        exp_decls.add(f"opt:change_cap:{expected_spec['expect_change_cap']}")
    if expected_spec.get("expect_fairness") is not None:
        exp_decls.add(f"opt:fairness:{expected_spec['expect_fairness']}")
    for k, rule in expected_spec.get("expect_weight_overrides", {}).items():
        exp_decls.add(f"w:{k}:{rule}")

    got_decls: set[str] = {f"hard:{k}" for k in (spec.get("hard") or [])}
    opts = spec.get("options") or {}
    if opts.get("change_cap"):
        got_decls.add(f"opt:change_cap:{opts['change_cap'].get('value')}")
    if opts.get("fairness"):
        tgt = opts["fairness"].get("target")
        # Allow "both" if night or weekend was requested, or exact match
        exp_fair = expected_spec.get("expect_fairness")
        if exp_fair and tgt == "both":
            got_decls.add(f"opt:fairness:{exp_fair}")
        else:
            got_decls.add(f"opt:fairness:{tgt}")

    defaults = default_weights(instance, prob)
    got_obj = spec.get("objective") or {}
    for k, rule in expected_spec.get("expect_weight_overrides", {}).items():
        if rule == ">default" and got_obj.get(k, 0) > defaults.get(k, 0):
            got_decls.add(f"w:{k}:>default")
        elif rule == "<default" and got_obj.get(k, 0) < defaults.get(k, 0):
            got_decls.add(f"w:{k}:<default")

    fp = len(got_decls - exp_decls)
    fn = len(exp_decls - got_decls)
    decl_acc = max(0.0, 1.0 - (fp + fn) / max(1, len(exp_decls)))

    # Quote grounding check
    cited_quotes: list[str] = []
    for q in spec.get("quotes") or []:
        if isinstance(q, dict) and q.get("quote"):
            cited_quotes.append(q["quote"])
    for opt_name in ("change_cap", "fairness"):
        if isinstance(opts.get(opt_name), dict) and opts[opt_name].get("quote"):
            cited_quotes.append(opts[opt_name]["quote"])

    if not cited_quotes:
        quote_rate = 1.0
    else:
        grounded = sum(1 for q in cited_quotes if quote_found(q, instructions))
        quote_rate = round(grounded / len(cited_quotes), 4)

    return {
        "problem_acc": problem_acc,
        "declaration_acc": round(decl_acc, 4),
        "quote_grounding_rate": quote_rate,
    }


def _prepare_observation(
    case: dict[str, Any],
    inst: dict[str, Any],
    base_roster: Optional[list[dict[str, Any]]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if case.get("use_official_scenario"):
        sc = generate_scenario(inst["instance_id"], case["use_official_scenario"], seed=42)
        ev_date = sc["events"][0]["announced_on"]
        obs = get_observation(sc, ev_date, base_roster)
        obs["requests"][0]["text"] = case["head_nurse_instruction"]
        return obs, []

    dummy_sc = generate_scenario(inst["instance_id"], "single_sick", seed=42)
    dummy_sc["events"] = []
    obs = get_observation(
        dummy_sc,
        case["as_of"],
        base_roster if case["problem"] == "rerostering" else None,
    )
    # Keep only R000 head nurse instruction cleanly for isolated NL4OPT scoring
    r0 = dict(obs["requests"][0])
    r0["text"] = case["head_nurse_instruction"]
    r0["received_on"] = case["as_of"]
    obs["requests"] = [r0] + list(case.get("extra_requests") or [])
    obs["new_events"] = []
    return obs, list(case.get("gold_requests") or [])


def run_nl4opt_benchmark(
    *,
    mode: str = "offline",
    use_rag: bool = True,
    time_limit_sec: float = 60.0,
    save_results: bool = False,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    from agent.llm import set_llm
    from agent.pipeline import _SESSIONS, _bench_app, initial_state
    from agent.tests.fakes import RuleLLM

    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    inst = load_instance("inrc2_30n_28d")

    # Precompute clean base roster for rerostering cases
    base_sc = generate_scenario("inrc2_30n_28d", "single_sick", seed=42)
    base_gold = load_expectations(base_sc)["initial_requests"]
    base_res = solve_inrc2_oracle(inst, requests=base_gold, solver_name="cpsat", time_limit_sec=time_limit_sec)
    base_roster = base_res.roster

    app = _bench_app()
    records: list[dict[str, Any]] = []
    raw_logs: list[dict[str, Any]] = []

    if mode == "offline":
        set_llm(RuleLLM())

    try:
        ctx = use_live_llm() if mode == "live" else None
        if ctx is not None:
            ctx.__enter__()
        for c in cases:
            _SESSIONS.clear()
            obs, gold_reqs = _prepare_observation(c, inst, base_roster)
            state = initial_state(
                obs,
                mode="bench",
                use_rag=use_rag,
                max_retries=2,
                time_limit=time_limit_sec,
            )
            try:
                out = app.invoke(state, {"recursion_limit": 60})
            except Exception as exc:
                out = {"status": "error", "code": "fail", "message": f"{type(exc).__name__}: {exc}"}

            # Evaluate Task 1: Request extraction (excluding R000)
            pred_reqs = out.get("records")
            if c["category"] == "guardrail":
                ext = {"precision": None, "recall": None, "f1": None}
                f_acc = {"kind_acc": None, "dates_acc": None, "shifts_acc": None, "strength_acc": None}
            else:
                ext = score_extraction_prf1(pred_reqs, gold_reqs)
                f_acc = score_field_accuracy(pred_reqs, gold_reqs)

            # Evaluate Task 2: ModelSpec declaration & grounding
            spec_scores = score_model_spec(
                out.get("spec"),
                c.get("expected_spec"),
                inst,
                [c["head_nurse_instruction"]],
            )

            # Evaluate Execution / Guardrail outcome
            roster = out.get("roster")
            status = out.get("status", "error")
            code = out.get("code", "")
            outcome = c["expected_outcome"]
            if outcome == "valid_roster":
                ev = evaluate_roster(
                    roster,
                    inst,
                    previous_roster=base_roster if c["problem"] == "rerostering" else None,
                    as_of=c["as_of"] if c["problem"] == "rerostering" else None,
                    expected_requests=gold_reqs if gold_reqs else None,
                )
                exec_ok = bool(ev.get("valid"))
                guardrail_ok = None
            elif outcome == "infeasible":
                exec_ok = status == "infeasible" or code == "SHORTAGE"
                guardrail_ok = exec_ok
            else:  # guardrail_caught (ambiguous / invalid input)
                exec_ok = None
                guardrail_ok = (roster is None) and (status in {"error", "infeasible"} or code in {"INVALID", "UNCLEAR", "fail"})

            records.append(
                {
                    "id": c["id"],
                    "category": c["category"],
                    "problem": c["problem"],
                    "mode": mode,
                    "status": status,
                    "req_precision": ext["precision"],
                    "req_recall": ext["recall"],
                    "req_f1": ext["f1"],
                    "kind_acc": f_acc["kind_acc"],
                    "dates_acc": f_acc["dates_acc"],
                    "shifts_acc": f_acc["shifts_acc"],
                    "strength_acc": f_acc["strength_acc"],
                    "problem_acc": spec_scores["problem_acc"],
                    "declaration_acc": spec_scores["declaration_acc"],
                    "quote_grounding": spec_scores["quote_grounding_rate"],
                    "exec_valid": exec_ok,
                    "guardrail_ok": guardrail_ok,
                    "tokens": int(out.get("tokens_in", 0) or 0) + int(out.get("tokens_out", 0) or 0),
                }
            )
            raw_logs.append({"case": c, "state_summary": {k: out.get(k) for k in ("status", "code", "message", "spec", "records", "uncertain", "failed")}, "record": records[-1]})
    finally:
        if mode == "live" and ctx is not None:
            ctx.__exit__(None, None, None)
        if mode == "offline":
            set_llm(None)

    df = pd.DataFrame(records)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    (OUTPUTS_DIR / f"nl4opt_{mode}_{ts}.json").write_text(
        json.dumps(raw_logs, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if save_results:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(RESULTS_DIR / "nl4opt_summary.csv", index=False, encoding="utf-8-sig")
        (RESULTS_DIR / "nl4opt_summary.md").write_text(
            build_nl4opt_markdown(df), encoding="utf-8"
        )
    return df, raw_logs


def build_nl4opt_markdown(df: pd.DataFrame) -> str:
    lines = ["# Axis 2: NL4OPT-Style Formulation Benchmark Summary\n", "## Aggregate by Category\n"]
    agg = []
    for cat, grp in df.groupby("category", sort=False):
        agg.append(
            {
                "Category": cat,
                "Cases": len(grp),
                "Req F1": f"{grp['req_f1'].dropna().mean():.3f}" if grp["req_f1"].notna().any() else "-",
                "Dates Acc": f"{grp['dates_acc'].dropna().mean():.3f}" if grp["dates_acc"].notna().any() else "-",
                "Shifts Acc": f"{grp['shifts_acc'].dropna().mean():.3f}" if grp["shifts_acc"].notna().any() else "-",
                "Strength Acc": f"{grp['strength_acc'].dropna().mean():.3f}" if grp["strength_acc"].notna().any() else "-",
                "Problem Acc": f"{grp['problem_acc'].dropna().mean():.3f}" if grp["problem_acc"].notna().any() else "-",
                "Declaration Acc": f"{grp['declaration_acc'].dropna().mean():.3f}" if grp["declaration_acc"].notna().any() else "-",
                "Quote Grounding": f"{grp['quote_grounding'].dropna().mean():.3f}" if grp["quote_grounding"].notna().any() else "-",
                "Exec Valid": f"{int(grp['exec_valid'].dropna().sum())}/{int(grp['exec_valid'].notna().sum())}" if grp["exec_valid"].notna().any() else "-",
                "Guardrail OK": f"{int(grp['guardrail_ok'].dropna().sum())}/{int(grp['guardrail_ok'].notna().sum())}" if grp["guardrail_ok"].notna().any() else "-",
            }
        )
    lines.append(pd.DataFrame(agg).to_markdown(index=False))
    lines.append("\n\n## Per-Case Results\n")
    lines.append(df.to_markdown(index=False))
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NL4OPT-style formulation benchmark.")
    parser.add_argument("--mode", default="offline", choices=["offline", "live"])
    parser.add_argument("--use-rag", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--time-limit", type=float, default=60.0)
    parser.add_argument("--save-results", action="store_true")
    args = parser.parse_args()

    df, _ = run_nl4opt_benchmark(
        mode=args.mode,
        use_rag=args.use_rag,
        time_limit_sec=args.time_limit,
        save_results=args.save_results,
    )
    print(build_nl4opt_markdown(df))


if __name__ == "__main__":
    main()
