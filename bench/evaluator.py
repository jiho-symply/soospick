"""Independent evaluator for INRC-II 28-day rostering & rerostering.

Combines:
1. Hard constraint verification via `data.validate_roster` (H1-H4, frozen past, hard requests).
2. INRC-II Soft objective calculation (S1-S7) with prior-month `history` boundary semantics.
3. Rerostering perturbation count and fairness metrics.
4. Natural-language request parsing accuracy against `data.load_expectations`.
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Optional

import numpy as np

from data import normalize_requests, resolve_requests, validate_roster
from data.instances import days_between
from data.modeling import evaluate_modeling_answer
from data.validation import roster_index


def _resolve_active(
    instance: dict[str, Any],
    requests: Optional[list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    if not requests:
        return []
    norm = normalize_requests(requests, {"instance": instance})
    if norm.get("status") != "ok":
        return []
    return resolve_requests(norm["requests"])


def _compute_soft_penalties(
    assignments: dict[tuple[str, str], dict[str, Any]],
    instance: dict[str, Any],
    active_requests: list[dict[str, Any]],
) -> dict[str, Any]:
    dates = days_between(instance["start_date"], instance["end_date"])
    weights = instance["source_objective"]["weights"]
    contracts = {c["contract_id"]: c for c in instance["contracts"]}
    shift_types = {s["shift_id"]: s for s in instance["shift_types"]}
    history = {h["nurse_id"]: h for h in instance["history"]}

    # Coverage target adjustments from active coverage_change requests
    cov_delta: Counter[tuple[str, str, str]] = Counter()
    pref_reqs: list[dict[str, Any]] = []
    for req in active_requests:
        if req["kind"] == "coverage_change":
            for d in req["dates"]:
                for sh in req["shifts"]:
                    cov_delta[(d, sh, req["skill"])] += req["delta"]
        elif req["kind"] == "preference":
            pref_reqs.append(req)

    # S1: Optimal coverage shortfall
    actual_cov = Counter(
        (d, a["shift"], a["skill"])
        for (_, d), a in assignments.items()
        if a["shift"] != "OFF"
    )
    w_s1 = int(weights.get("optimal_coverage", 30))
    s1_pen = 0
    for row in instance["coverage"]:
        key = (row["date"], row["shift"], row["skill"])
        target = max(0, int(row["target"]) + cov_delta[key])
        if actual_cov[key] < target:
            s1_pen += w_s1 * (target - actual_cov[key])

    # S2a (consecutive same shift), S2b (consecutive work), S3 (consecutive off)
    w_s2_shift = int(weights.get("consecutive_same_shift", 15))
    w_s2_work = int(weights.get("consecutive_work", 30))
    w_s3_off = int(weights.get("consecutive_off", 30))
    w_s5 = int(weights.get("complete_weekends", 30))
    w_s6 = int(weights.get("total_assignments", 20))
    w_s7 = int(weights.get("working_weekends", 30))

    s2_shift_pen = 0
    s2_work_pen = 0
    s3_off_pen = 0
    s5_pen = 0
    s6_pen = 0
    s7_pen = 0

    weekends = [(dates[5], dates[6]), (dates[12], dates[13]), (dates[19], dates[20]), (dates[26], dates[27])]
    night_counts: list[int] = []
    weekend_counts: list[int] = []

    for nurse in instance["nurses"]:
        nid = nurse["nurse_id"]
        c = contracts[nurse["contract_id"]]
        h = history[nid]

        prev_shift = h["last_shift"]
        same_len = int(h["consecutive_same_shift"])
        work_len = int(h["consecutive_work"])
        off_len = int(h["consecutive_off"])

        work_days_in_horizon = 0
        night_days = 0

        for d in dates:
            sh = assignments[(nid, d)]["shift"]
            if sh == "Night":
                night_days += 1

            # --- Consecutive same working shift (S2a) ---
            if sh == prev_shift:
                if sh != "OFF":
                    same_len += 1
                    st_max = int(shift_types[sh]["max_consecutive"])
                    if same_len > st_max:
                        s2_shift_pen += w_s2_shift
            else:
                if prev_shift != "OFF" and prev_shift in shift_types:
                    st_min = int(shift_types[prev_shift]["min_consecutive"])
                    if 0 < same_len < st_min:
                        s2_shift_pen += w_s2_shift * (st_min - same_len)
                same_len = 1 if sh != "OFF" else 0

            # --- Consecutive work / off (S2b & S3) ---
            if sh != "OFF":
                work_days_in_horizon += 1
                if off_len > 0:
                    min_off = int(c["min_consecutive_off"])
                    if off_len < min_off:
                        s3_off_pen += w_s3_off * (min_off - off_len)
                    off_len = 0
                work_len += 1
                max_work = int(c["max_consecutive_work"])
                if work_len > max_work:
                    s2_work_pen += w_s2_work
            else:
                if work_len > 0:
                    min_work = int(c["min_consecutive_work"])
                    if work_len < min_work:
                        s2_work_pen += w_s2_work * (min_work - work_len)
                    work_len = 0
                off_len += 1
                max_off = int(c["max_consecutive_off"])
                if off_len > max_off:
                    s3_off_pen += w_s3_off

            prev_shift = sh

        # S5: Complete weekends & S7: Working weekends
        wk_in_horizon = 0
        for sat, sun in weekends:
            sat_w = assignments[(nid, sat)]["shift"] != "OFF"
            sun_w = assignments[(nid, sun)]["shift"] != "OFF"
            if sat_w or sun_w:
                wk_in_horizon += 1
            if c.get("complete_weekends") and (sat_w != sun_w):
                s5_pen += w_s5

        # S6: Total assignments across planning context
        tot_assign = int(h["total_assignments"]) + work_days_in_horizon
        if tot_assign < int(c["min_assignments"]):
            s6_pen += w_s6 * (int(c["min_assignments"]) - tot_assign)
        elif tot_assign > int(c["max_assignments"]):
            s6_pen += w_s6 * (tot_assign - int(c["max_assignments"]))

        # S7: Working weekends across planning context
        tot_wk = int(h["total_working_weekends"]) + wk_in_horizon
        if tot_wk > int(c["max_working_weekends"]):
            s7_pen += w_s7 * (tot_wk - int(c["max_working_weekends"]))

        night_counts.append(night_days)
        weekend_counts.append(wk_in_horizon)

    # S4: Shift-off preferences
    w_s4 = int(weights.get("preferences", 10))
    s4_pen = 0
    for req in pref_reqs:
        nid = req["nurse_id"]
        pref_shifts = set(req["shifts"])
        for d in req["dates"]:
            if (nid, d) in assignments and assignments[(nid, d)]["shift"] in pref_shifts:
                s4_pen += w_s4

    soft_total = s1_pen + s2_shift_pen + s2_work_pen + s3_off_pen + s4_pen + s5_pen + s6_pen + s7_pen
    return {
        "soft_total": soft_total,
        "s1_optimal_coverage": s1_pen,
        "s2_consecutive_same_shift": s2_shift_pen,
        "s2_consecutive_work": s2_work_pen,
        "s3_consecutive_off": s3_off_pen,
        "s4_preferences": s4_pen,
        "s5_complete_weekends": s5_pen,
        "s6_total_assignments": s6_pen,
        "s7_working_weekends": s7_pen,
        "night_std": round(float(np.std(night_counts)), 3) if night_counts else None,
        "weekend_std": round(float(np.std(weekend_counts)), 3) if weekend_counts else None,
    }


def _compute_realistic_metrics(
    assignments: dict[tuple[str, str], dict[str, Any]],
    instance: dict[str, Any],
) -> dict[str, Any]:
    """Measure operational realism metrics: night spread, max consec nights, recovery violations, 1-day offs."""
    dates = days_between(instance["start_date"], instance["end_date"])
    nurse_skilled = [n["nurse_id"] for n in instance["nurses"] if "Nurse" in n["skills"]]
    night_pool = set(nurse_skilled) if nurse_skilled else {n["nurse_id"] for n in instance["nurses"]}
    night_pool_counts: list[int] = []
    max_consec_night = 0
    n_1off_ed = 0
    one_day_off = 0

    for n in instance["nurses"]:
        nid = n["nurse_id"]
        seq = [assignments[(nid, d)]["shift"] for d in dates]
        if nid in night_pool:
            night_pool_counts.append(sum(1 for sh in seq if sh == "Night"))
        cur = 0
        for i, sh in enumerate(seq):
            if sh == "Night":
                cur += 1
                if cur > max_consec_night:
                    max_consec_night = cur
            else:
                cur = 0
            if i >= 2 and seq[i - 2] == "Night" and seq[i - 1] == "OFF" and sh in ("Early", "Day"):
                n_1off_ed += 1
            if 0 < i < len(seq) - 1 and seq[i - 1] != "OFF" and seq[i] == "OFF" and seq[i + 1] != "OFF":
                one_day_off += 1

    night_min = min(night_pool_counts) if night_pool_counts else None
    night_max = max(night_pool_counts) if night_pool_counts else None
    night_spread = (night_max - night_min) if (night_min is not None and night_max is not None) else None
    return {
        "night_min": night_min,
        "night_max": night_max,
        "night_spread": night_spread,
        "max_consec_night": max_consec_night,
        "n_1off_ed_count": n_1off_ed,
        "one_day_off_count": one_day_off,
    }


def evaluate_roster(
    roster: Optional[list[dict[str, Any]]],
    instance: dict[str, Any],
    *,
    previous_roster: Optional[list[dict[str, Any]]] = None,
    as_of: Optional[str] = None,
    expected_requests: Optional[list[dict[str, Any]]] = None,
    gold_answer: Optional[dict[str, Any]] = None,
    oracle_obj: Optional[float] = None,
) -> dict[str, Any]:
    """Evaluate a roster for hard validity, INRC-II soft objective (S1-S7), gold modeling cross-check, perturbation, and fairness."""
    if roster is None:
        return {
            "valid": False,
            "hard_error_count": None,
            "hard_errors": [],
            "soft_total": None,
            "night_min": None,
            "night_max": None,
            "night_spread": None,
            "max_consec_night": None,
            "n_1off_ed_count": None,
            "one_day_off_count": None,
            "changes_from_base": None,
            "optimality_gap_pct": None,
            "gold_valid": False,
            "gold_objective": None,
            "gold_cost_by_component": None,
            "evaluator_matches_gold": None,
        }

    hard_report = validate_roster(
        roster,
        instance,
        previous_roster=previous_roster,
        as_of=as_of,
        requests=expected_requests,
    )
    assignments, struct_errors = roster_index(roster, instance)
    if struct_errors:
        return {
            "valid": False,
            "hard_error_count": len(hard_report["errors"]),
            "hard_errors": hard_report["errors"][:25],
            "soft_total": None,
            "night_min": None,
            "night_max": None,
            "night_spread": None,
            "max_consec_night": None,
            "n_1off_ed_count": None,
            "one_day_off_count": None,
            "changes_from_base": None,
            "optimality_gap_pct": None,
            "gold_valid": False,
            "gold_objective": None,
            "gold_cost_by_component": None,
            "evaluator_matches_gold": None,
        }

    active = _resolve_active(instance, expected_requests)
    soft = _compute_soft_penalties(assignments, instance, active)
    realistic_metrics = _compute_realistic_metrics(assignments, instance)

    changes_from_base: Optional[int] = None
    if previous_roster is not None:
        prev_idx, prev_err = roster_index(previous_roster, instance)
        if not prev_err:
            changes_from_base = sum(
                1 for k, v in assignments.items() if prev_idx.get(k) != v
            )

    gold_valid: Optional[bool] = None
    gold_objective: Optional[int] = None
    gold_cost_by_component: Optional[dict[str, int]] = None
    evaluator_matches_gold: Optional[bool] = None

    if gold_answer is not None:
        try:
            gold_res = evaluate_modeling_answer(gold_answer, roster)
            gold_valid = bool(gold_res["valid"])
            gold_objective = int(gold_res["objective"])
            gold_cost_by_component = gold_res["cost_by_component"]
            if hard_report["valid"] and gold_valid:
                change_cost = 5 * (changes_from_base or 0) if previous_roster is not None else 0
                evaluator_matches_gold = (soft["soft_total"] + change_cost) == gold_objective
            else:
                evaluator_matches_gold = hard_report["valid"] == gold_valid
        except ValueError:
            gold_valid = False
            gold_objective = None
            gold_cost_by_component = None
            evaluator_matches_gold = False

    gap_pct: Optional[float] = None
    compare_obj = gold_objective if (gold_answer is not None and gold_objective is not None) else soft["soft_total"]
    if hard_report["valid"] and oracle_obj is not None and oracle_obj > 0 and compare_obj is not None:
        gap_pct = round((compare_obj - oracle_obj) / oracle_obj * 100.0, 2)

    return {
        "valid": bool(hard_report["valid"]),
        "hard_error_count": len(hard_report["errors"]),
        "hard_errors": hard_report["errors"][:25],
        **soft,
        **realistic_metrics,
        "changes_from_base": changes_from_base,
        "optimality_gap_pct": gap_pct,
        "gold_valid": gold_valid,
        "gold_objective": gold_objective,
        "gold_cost_by_component": gold_cost_by_component,
        "evaluator_matches_gold": evaluator_matches_gold,
    }


def _canonical_req_tuple(req: dict[str, Any]) -> tuple[Any, ...]:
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


def evaluate_parsed_requests(
    parsed_requests: Optional[list[dict[str, Any]]],
    expected_requests: list[dict[str, Any]],
) -> dict[str, Any]:
    """Score agent's structured NL parsing against `data.load_expectations()` gold requests."""
    exp_items = {
        r["request_id"]: r
        for r in expected_requests
        if r.get("kind") != "planning_instruction"
    }
    if parsed_requests is None:
        return {
            "expected_count": len(exp_items),
            "parsed_count": None,
            "exact_matches": None,
            "exact_match_rate": None,
            "missing_ids": sorted(exp_items.keys()),
            "extra_ids": [],
        }

    got_items = {
        r["request_id"]: r
        for r in parsed_requests
        if isinstance(r, dict) and r.get("request_id") and r.get("kind") != "planning_instruction"
    }

    matched_ids = sorted(set(exp_items.keys()) & set(got_items.keys()))
    exact_matches = sum(
        1
        for rid in matched_ids
        if _canonical_req_tuple(exp_items[rid]) == _canonical_req_tuple(got_items[rid])
    )
    exp_cnt = len(exp_items)
    return {
        "expected_count": exp_cnt,
        "parsed_count": len(got_items),
        "matched_ids": len(matched_ids),
        "exact_matches": exact_matches,
        "exact_match_rate": round(exact_matches / exp_cnt, 4) if exp_cnt > 0 else 1.0,
        "missing_ids": sorted(set(exp_items.keys()) - set(got_items.keys())),
        "extra_ids": sorted(set(got_items.keys()) - set(exp_items.keys())),
    }
