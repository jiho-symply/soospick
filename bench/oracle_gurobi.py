"""Gurobi MIP Oracle solver for INRC-II 28-day rostering and rerostering."""

from __future__ import annotations

import time
from collections import Counter
from typing import Any, Optional

import gurobipy as gp
from gurobipy import GRB

from bench.interface import StageResult
from data import normalize_requests, resolve_requests
from data.instances import days_between, work_shifts
from data.validation import roster_index


def solve_inrc2_gurobi(
    instance: dict[str, Any],
    *,
    requests: Optional[list[dict[str, Any]]] = None,
    previous_roster: Optional[list[dict[str, Any]]] = None,
    as_of: Optional[str] = None,
    perturbation_weight: float = 5.0,
    time_limit_sec: float = 15.0,
    verbose: bool = False,
) -> StageResult:
    """Solve an INRC-II 28-day instance (initial or rerostering) with Gurobi."""
    t0 = time.perf_counter()
    dates = days_between(instance["start_date"], instance["end_date"])
    H = len(dates)
    date_to_idx = {d: idx for idx, d in enumerate(dates)}
    shift_ids = work_shifts(instance)
    nurses = instance["nurses"]
    nurse_ids = [n["nurse_id"] for n in nurses]
    nurse_skills = {n["nurse_id"]: list(n["skills"]) for n in nurses}
    contracts = {c["contract_id"]: c for c in instance["contracts"]}
    history = {h["nurse_id"]: h for h in instance["history"]}
    weights = instance["source_objective"]["weights"]
    forbidden = {tuple(p) for p in instance["rules"]["forbidden_successions"]}

    # Resolve structured requests
    active: list[dict[str, Any]] = []
    if requests:
        norm = normalize_requests(requests, {"instance": instance})
        if norm.get("status") != "ok":
            return StageResult(
                status="error",
                message=f"Invalid requests passed to oracle: {norm}",
                elapsed_sec=round(time.perf_counter() - t0, 4),
            )
        active = resolve_requests(norm["requests"])

    cov_delta: Counter[tuple[str, str, str]] = Counter()
    unavail_pairs: set[tuple[str, int, str]] = set()
    pref_pairs: list[tuple[str, int, str]] = []

    for req in active:
        if req["kind"] == "coverage_change":
            for d in req["dates"]:
                for sh in req["shifts"]:
                    cov_delta[(d, sh, req["skill"])] += req["delta"]
        elif req["kind"] == "unavailability":
            for d in req["dates"]:
                di = date_to_idx[d]
                for sh in req["shifts"]:
                    unavail_pairs.add((req["nurse_id"], di, sh))
        elif req["kind"] == "preference":
            for d in req["dates"]:
                di = date_to_idx[d]
                for sh in req["shifts"]:
                    pref_pairs.append((req["nurse_id"], di, sh))

    prev_idx: dict[tuple[str, str], dict[str, Any]] = {}
    if previous_roster is not None:
        prev_idx, prev_errs = roster_index(previous_roster, instance)
        if prev_errs:
            return StageResult(
                status="error",
                message=f"Invalid previous_roster: {prev_errs[:3]}",
                elapsed_sec=round(time.perf_counter() - t0, 4),
            )

    try:
        model = gp.Model(f"inrc2_{instance['instance_id']}")
        model.Params.OutputFlag = 1 if verbose else 0
        model.Params.TimeLimit = time_limit_sec

        # Decision variables x[n, d, s, k] only for valid skills k
        x_keys = [
            (n, d, s, k)
            for n in nurse_ids
            for d in range(H)
            for s in shift_ids
            for k in nurse_skills[n]
        ]
        x = model.addVars(x_keys, vtype=GRB.BINARY, name="x")
        u = model.addVars(nurse_ids, range(H), shift_ids, vtype=GRB.BINARY, name="u")
        w = model.addVars(nurse_ids, range(H), vtype=GRB.BINARY, name="w")

        # Link u[n, d, s] = sum_k x[n, d, s, k] and H1: w[n, d] = sum_s u[n, d, s] <= 1
        for n in nurse_ids:
            sks = nurse_skills[n]
            for d in range(H):
                for s in shift_ids:
                    model.addConstr(
                        gp.quicksum(x[n, d, s, k] for k in sks) == u[n, d, s],
                        name=f"link_u_{n}_{d}_{s}",
                    )
                model.addConstr(
                    gp.quicksum(u[n, d, s] for s in shift_ids) == w[n, d],
                    name=f"one_shift_{n}_{d}",
                )

        # Frozen past assignments (day < as_of)
        if previous_roster is not None and as_of is not None:
            for n in nurse_ids:
                for d_idx, d_str in enumerate(dates):
                    if d_str < as_of:
                        prev_a = prev_idx[(n, d_str)]
                        if prev_a["shift"] == "OFF":
                            model.addConstr(w[n, d_idx] == 0, name=f"freeze_off_{n}_{d_idx}")
                        else:
                            model.addConstr(
                                x[n, d_idx, prev_a["shift"], prev_a["skill"]] == 1,
                                name=f"freeze_on_{n}_{d_idx}",
                            )

        # Hard unavailability requests
        for n, d_idx, sh in unavail_pairs:
            if n in nurse_skills and sh in shift_ids:
                model.addConstr(u[n, d_idx, sh] == 0, name=f"unavail_{n}_{d_idx}_{sh}")

        # H3: Forbidden shift successions (history -> day 0, and day d -> day d+1)
        for n in nurse_ids:
            last_sh = history[n]["last_shift"]
            for s_next in shift_ids:
                if (last_sh, s_next) in forbidden:
                    model.addConstr(u[n, 0, s_next] == 0, name=f"forb_hist_{n}_{s_next}")
            for d in range(H - 1):
                for s1, s2 in forbidden:
                    if s1 in shift_ids and s2 in shift_ids:
                        model.addConstr(
                            u[n, d, s1] + u[n, d + 1, s2] <= 1,
                            name=f"forb_{n}_{d}_{s1}_{s2}",
                        )

        # H2: Minimum skill coverage + S1 optimal target shortfall
        w_s1 = int(weights.get("optimal_coverage", 30))
        s1_terms = []
        for row in instance["coverage"]:
            d_str = row["date"]
            d_idx = date_to_idx[d_str]
            sh = row["shift"]
            sk = row["skill"]
            delta = cov_delta[(d_str, sh, sk)]
            min_req = int(row["minimum"]) + delta
            opt_req = max(0, int(row["target"]) + delta)
            if min_req < 0:
                return StageResult(
                    status="infeasible",
                    message=f"Negative minimum coverage after delta on {d_str} {sh} {sk}.",
                    elapsed_sec=round(time.perf_counter() - t0, 4),
                )
            qualified = [n for n in nurse_ids if sk in nurse_skills[n]]
            cov_expr = gp.quicksum(x[n, d_idx, sh, sk] for n in qualified)
            if min_req > 0:
                model.addConstr(cov_expr >= min_req, name=f"min_cov_{d_idx}_{sh}_{sk}")
            if opt_req > 0:
                under = model.addVar(lb=0.0, vtype=GRB.CONTINUOUS, name=f"u_opt_{d_idx}_{sh}_{sk}")
                model.addConstr(cov_expr + under >= opt_req, name=f"opt_cov_{d_idx}_{sh}_{sk}")
                s1_terms.append(w_s1 * under)

        # Soft objectives: S2b (max consec work), S3 (max consec off), S4 (prefs), S5 (complete wknd), S6, S7
        w_s2_work = int(weights.get("consecutive_work", 30))
        w_s3_off = int(weights.get("consecutive_off", 30))
        w_s4 = int(weights.get("preferences", 10))
        w_s5 = int(weights.get("complete_weekends", 30))
        w_s6 = int(weights.get("total_assignments", 20))
        w_s7 = int(weights.get("working_weekends", 30))

        soft_terms = list(s1_terms)

        # S4 preferences
        for n, d_idx, sh in pref_pairs:
            if n in nurse_skills and sh in shift_ids:
                soft_terms.append(w_s4 * u[n, d_idx, sh])

        weekends = [(5, 6), (12, 13), (19, 20), (26, 27)]
        for nurse in nurses:
            nid = nurse["nurse_id"]
            c = contracts[nurse["contract_id"]]
            h = history[nid]

            # S5 & S7: Weekends
            wk_vars = []
            for wk_i, (sat, sun) in enumerate(weekends):
                wk_w = model.addVar(vtype=GRB.BINARY, name=f"wk_{nid}_{wk_i}")
                model.addConstr(wk_w >= w[nid, sat], name=f"wk_sat_{nid}_{wk_i}")
                model.addConstr(wk_w >= w[nid, sun], name=f"wk_sun_{nid}_{wk_i}")
                wk_vars.append(wk_w)
                if c.get("complete_weekends"):
                    cw_pen = model.addVar(lb=0.0, vtype=GRB.CONTINUOUS, name=f"cw_{nid}_{wk_i}")
                    model.addConstr(cw_pen >= w[nid, sat] - w[nid, sun], name=f"cw1_{nid}_{wk_i}")
                    model.addConstr(cw_pen >= w[nid, sun] - w[nid, sat], name=f"cw2_{nid}_{wk_i}")
                    soft_terms.append(w_s5 * cw_pen)

            wk_over = model.addVar(lb=0.0, vtype=GRB.CONTINUOUS, name=f"wk_over_{nid}")
            model.addConstr(
                int(h["total_working_weekends"]) + gp.quicksum(wk_vars) - wk_over
                <= int(c["max_working_weekends"]),
                name=f"s7_{nid}",
            )
            soft_terms.append(w_s7 * wk_over)

            # S6: Total assignments
            tot_w = int(h["total_assignments"]) + gp.quicksum(w[nid, d] for d in range(H))
            tot_u = model.addVar(lb=0.0, vtype=GRB.CONTINUOUS, name=f"tot_u_{nid}")
            tot_o = model.addVar(lb=0.0, vtype=GRB.CONTINUOUS, name=f"tot_o_{nid}")
            model.addConstr(tot_w + tot_u >= int(c["min_assignments"]), name=f"s6_min_{nid}")
            model.addConstr(tot_w - tot_o <= int(c["max_assignments"]), name=f"s6_max_{nid}")
            soft_terms.append(w_s6 * (tot_u + tot_o))

            # S2b: Max consecutive work (with history prefix)
            max_cw = int(c["max_consecutive_work"])
            hist_cw = int(h["consecutive_work"])
            for d in range(H):
                win_len = max_cw + 1
                if d + 1 >= win_len:
                    over_cw = model.addVar(lb=0.0, vtype=GRB.CONTINUOUS, name=f"ocw_{nid}_{d}")
                    model.addConstr(
                        gp.quicksum(w[nid, j] for j in range(d - max_cw, d + 1)) - over_cw <= max_cw,
                        name=f"s2b_{nid}_{d}",
                    )
                    soft_terms.append(w_s2_work * over_cw)
                elif hist_cw > 0 and (d + 1 + hist_cw) > max_cw:
                    # Boundary carryover from history
                    need_work_days = d + 1
                    over_cw = model.addVar(lb=0.0, vtype=GRB.CONTINUOUS, name=f"ocwh_{nid}_{d}")
                    model.addConstr(
                        gp.quicksum(w[nid, j] for j in range(d + 1)) - over_cw <= need_work_days - 1,
                        name=f"s2bh_{nid}_{d}",
                    )
                    soft_terms.append(w_s2_work * over_cw)

            # S3: Max consecutive off
            max_co = int(c["max_consecutive_off"])
            if max_co + 1 <= H:
                for d in range(max_co, H):
                    over_co = model.addVar(lb=0.0, vtype=GRB.CONTINUOUS, name=f"oco_{nid}_{d}")
                    model.addConstr(
                        gp.quicksum(1 - w[nid, j] for j in range(d - max_co, d + 1)) - over_co <= max_co,
                        name=f"s3_{nid}_{d}",
                    )
                    soft_terms.append(w_s3_off * over_co)

        # Optional minimal perturbation objective for rerostering
        if previous_roster is not None and as_of is not None and perturbation_weight > 0.0:
            for n in nurse_ids:
                for d_idx, d_str in enumerate(dates):
                    if d_str >= as_of:
                        prev_a = prev_idx[(n, d_str)]
                        if prev_a["shift"] == "OFF":
                            soft_terms.append(perturbation_weight * w[n, d_idx])
                        else:
                            soft_terms.append(
                                perturbation_weight * (1 - x[n, d_idx, prev_a["shift"], prev_a["skill"]])
                            )

        model.setObjective(gp.quicksum(soft_terms), GRB.MINIMIZE)
        model.optimize()
        elapsed = round(time.perf_counter() - t0, 4)

        if model.Status in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
            return StageResult(
                status="infeasible",
                message="Gurobi proved the instance infeasible.",
                tool_calls=["gurobi_inrc2_oracle"],
                elapsed_sec=elapsed,
            )

        if model.SolCount == 0:
            return StageResult(
                status="timeout" if model.Status == GRB.TIME_LIMIT else "error",
                message=f"No solution found (Gurobi status={model.Status}).",
                tool_calls=["gurobi_inrc2_oracle"],
                elapsed_sec=elapsed,
            )

        roster: list[dict[str, Any]] = []
        for n in nurse_ids:
            sks = nurse_skills[n]
            for d_idx, d_str in enumerate(dates):
                assigned_sh = "OFF"
                assigned_sk: Optional[str] = None
                for s in shift_ids:
                    for k in sks:
                        if x[n, d_idx, s, k].X > 0.5:
                            assigned_sh = s
                            assigned_sk = k
                            break
                    if assigned_sh != "OFF":
                        break
                roster.append(
                    {
                        "nurse_id": n,
                        "date": d_str,
                        "shift": assigned_sh,
                        "skill": assigned_sk,
                    }
                )

        status = "optimal" if model.Status == GRB.OPTIMAL else "feasible"
        return StageResult(
            roster=roster,
            status=status,
            message=f"Solved with status={status}, MIPGap={round(float(model.MIPGap), 4)}.",
            tool_calls=["gurobi_inrc2_oracle"],
            elapsed_sec=elapsed,
        )

    except gp.GurobiError as exc:
        return StageResult(
            status="error",
            message=f"GurobiError ({exc.errno}): {exc}",
            tool_calls=["gurobi_inrc2_oracle"],
            elapsed_sec=round(time.perf_counter() - t0, 4),
        )
