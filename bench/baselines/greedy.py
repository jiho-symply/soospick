"""Deterministic rule-based greedy baseline for INRC-II 28-day rostering."""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Any, Optional

from bench.interface import StageResult
from data.instances import days_between


def run_greedy(
    observation: dict[str, Any],
    gold_requests: Optional[list[dict[str, Any]]] = None,
    time_limit: float = 15.0,
) -> StageResult:
    """Simple day-by-day greedy heuristic without MILP lookahead or NL guardrails.

    Respects `fixed_assignments` (`date < as_of`), `forbidden_successions`, and
    nurse skill eligibility, while greedily filling `(shift, skill)` coverage
    sorted by minimum descending then target descending. Intentionally lacks
    global feasibility/infeasibility detection and multi-day lookahead.
    """
    t0 = time.perf_counter()
    inst = observation["instance"]
    as_of = observation["as_of"]
    dates = days_between(inst["start_date"], inst["end_date"])
    nurses = inst["nurses"]
    nurse_skills = {n["nurse_id"]: set(n["skills"]) for n in nurses}
    contracts = {c["contract_id"]: c for c in inst["contracts"]}
    nurse_contract = {n["nurse_id"]: contracts[n["contract_id"]] for n in nurses}
    history = {h["nurse_id"]: h for h in inst["history"]}
    forbidden = {tuple(p) for p in inst["rules"]["forbidden_successions"]}

    # Initialize roster table with OFF or frozen assignments
    assign: dict[tuple[str, str], dict[str, Any]] = {
        (n["nurse_id"], d): {"shift": "OFF", "skill": None}
        for n in nurses
        for d in dates
    }
    for row in observation.get("fixed_assignments", []):
        assign[(row["nurse_id"], row["date"])] = {
            "shift": row["shift"],
            "skill": row.get("skill"),
        }

    # Group coverage rows by date
    cov_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in inst["coverage"]:
        cov_by_day[row["date"]].append(row)

    # Track total assignments so far per nurse (starting from history)
    work_counts = {n["nurse_id"]: int(history[n["nurse_id"]]["total_assignments"]) for n in nurses}
    for d in dates:
        if d < as_of:
            for n in nurses:
                if assign[(n["nurse_id"], d)]["shift"] != "OFF":
                    work_counts[n["nurse_id"]] += 1

    for d_idx, d in enumerate(dates):
        if d < as_of:
            continue
        prev_date = dates[d_idx - 1] if d_idx > 0 else None

        # Sort daily demands: positive minimum first, then highest target
        reqs = sorted(
            cov_by_day[d],
            key=lambda r: (-int(r["minimum"]), -int(r["target"]), r["shift"], r["skill"]),
        )
        for req in reqs:
            sh = req["shift"]
            sk = req["skill"]
            need = int(req["minimum"]) if int(req["minimum"]) > 0 else int(req["target"])
            if need <= 0:
                continue

            # Count already assigned (in case of future reruns)
            already = sum(
                1
                for n in nurses
                if assign[(n["nurse_id"], d)]["shift"] == sh
                and assign[(n["nurse_id"], d)]["skill"] == sk
            )
            rem = need - already
            if rem <= 0:
                continue

            candidates: list[tuple[int, str]] = []
            for n in nurses:
                nid = n["nurse_id"]
                if assign[(nid, d)]["shift"] != "OFF":
                    continue
                if sk not in nurse_skills[nid]:
                    continue
                prev_sh = (
                    assign[(nid, prev_date)]["shift"]
                    if prev_date is not None
                    else history[nid]["last_shift"]
                )
                if (prev_sh, sh) in forbidden:
                    continue
                # Score: prefer nurses furthest below their max_assignments
                slack = int(nurse_contract[nid]["max_assignments"]) - work_counts[nid]
                candidates.append((-slack, nid))

            candidates.sort()
            for _, nid in candidates[:rem]:
                assign[(nid, d)] = {"shift": sh, "skill": sk}
                work_counts[nid] += 1

    roster = [
        {
            "nurse_id": n["nurse_id"],
            "date": d,
            "shift": assign[(n["nurse_id"], d)]["shift"],
            "skill": assign[(n["nurse_id"], d)]["skill"],
        }
        for n in nurses
        for d in dates
    ]
    return StageResult(
        roster=roster,
        status="feasible",
        parsed_requests=[],
        message="Greedy heuristic baseline (no MILP optimization or NL request parsing).",
        tool_calls=["greedy_heuristic"],
        elapsed_sec=round(time.perf_counter() - t0, 4),
    )
