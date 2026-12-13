"""Build the INRC-II (re)rostering model in the solver IR from a checked ModelSpec.

The objective mirrors the benchmark evaluator (bench/evaluator.py) term by term:
S1 target shortfall, S2 same-shift and work run lengths (min and max, with history),
S3 off run lengths, S4 preferences, S5 complete weekends, S6 total assignments,
S7 working weekends. A run that is still open on the last day gets no minimum penalty,
as in the evaluator. Rerostering adds a per-cell change penalty (shift or skill differs).
"""
from __future__ import annotations

import os
from collections import Counter
from dataclasses import dataclass, field
from itertools import count

from data.instances import days_between
from solvers.ir import Model, Row

from .spec import ModelSpec

WEEKENDS = ((5, 6), (12, 13), (19, 20), (26, 27))   # day indexes, same as bench/evaluator.py


@dataclass
class Built:
    model: Model
    dates: list[str]
    nurse_ids: list[str]
    x: dict[tuple[str, int], list[tuple[str, str, str]]]   # (nurse, day) -> [(var, shift, skill)]
    const: int = 0                                          # objective constant (change terms)
    first_free: int = 0                                     # first day index that may change
    groups: Counter = field(default_factory=Counter)


def _index(roster):
    return {(r["nurse_id"], r["date"]): (r["shift"], r.get("skill")) for r in roster or []}


def realistic_enabled() -> bool:
    """Realistic scheduling tuning on top of the evaluator objective: REALISTIC_ROSTER env, default on."""
    return os.getenv("REALISTIC_ROSTER", "1").strip().lower() not in ("0", "false", "no", "off")


def build_model(instance: dict, active: list[dict], spec: ModelSpec, *,
                previous_roster: list[dict] | None = None, as_of: str | None = None,
                realistic: bool | None = None) -> Built:
    if realistic is None:
        realistic = realistic_enabled()
    dates = days_between(instance["start_date"], instance["end_date"])
    H = len(dates)
    day = {d: i for i, d in enumerate(dates)}
    shifts = [s["shift_id"] for s in instance["shift_types"]]
    contracts = {c["contract_id"]: c for c in instance["contracts"]}
    stypes = {s["shift_id"]: dict(s) for s in instance["shift_types"]}
    history = {h["nurse_id"]: h for h in instance["history"]}
    W = dict(spec.objective)
    has_obj = any(W.values())
    if realistic and has_obj:
        W["consecutive_off"] = max(W.get("consecutive_off", 0), 80)
        W["consecutive_work"] = max(W.get("consecutive_work", 0), 60)
        W["consecutive_same_shift"] = max(W.get("consecutive_same_shift", 0), 25)
        if "Night" in stypes:
            stypes["Night"]["min_consecutive"] = min(int(stypes["Night"]["min_consecutive"]), 2)
            stypes["Night"]["max_consecutive"] = min(int(stypes["Night"]["max_consecutive"]), 3)
        for sid in ("Early", "Late"):
            if sid in stypes:
                stypes[sid]["max_consecutive"] = min(int(stypes[sid]["max_consecutive"]), 4)
        if "Day" in stypes:
            stypes["Day"]["max_consecutive"] = min(int(stypes["Day"]["max_consecutive"]), 5)
    hard = set(spec.hard)
    m = Model()
    uid = count()
    built = Built(model=m, dates=dates, nurse_ids=[n["nurse_id"] for n in instance["nurses"]], x={})

    prev = _index(previous_roster)
    if spec.problem == "rerostering" and "FREEZE_PAST" in hard and previous_roster and as_of:
        built.first_free = day[as_of]
    first = built.first_free

    def row(terms, sense, rhs, group, weight=0):
        terms = [(v, c) for v, c in terms if c]
        if not terms:
            return
        soft = weight > 0
        m.add_row(Row(f"{group}#{next(uid)}", terms, sense, rhs, group, soft=soft, weight=weight))
        built.groups[group] += 1

    # ---------------------------------------------------------------- variables
    y, w = {}, {}
    for n in instance["nurses"]:
        nid = n["nurse_id"]
        for di, d in enumerate(dates):
            cell = []
            for s in shifts:
                for k in n["skills"]:                       # H4: only skills the nurse holds
                    name = f"x|{nid}|{di}|{s}|{k}"
                    if di < first:                          # FREEZE_PAST: fix by bounds
                        v = int(prev.get((nid, d)) == (s, k))
                        m.add_var(name, v, v)
                    else:
                        m.add_var(name)
                    cell.append((name, s, k))
            built.x[nid, di] = cell
            for s in shifts:
                y[nid, di, s] = m.add_var(f"y|{nid}|{di}|{s}")
                row([(y[nid, di, s], 1)] + [(v, -1) for v, s2, _ in cell if s2 == s], "==", 0, "link")
            w[nid, di] = m.add_var(f"w|{nid}|{di}")         # ub 1 -> H1 one shift a day
            row([(w[nid, di], 1)] + [(y[nid, di, s], -1) for s in shifts], "==", 0, "H1")

    # ---------------------------------------------------------------- coverage
    delta = Counter()
    for r in active:
        if r["kind"] == "coverage_change" and "COVERAGE_CHANGE" in hard:
            for d in r["dates"]:
                for s in r["shifts"]:
                    delta[d, s, r["skill"]] += r["delta"]
    holders = {k: [n["nurse_id"] for n in instance["nurses"] if k in n["skills"]] for k in instance["skills"]}
    for c in instance["coverage"]:
        di, s, k = day[c["date"]], c["shift"], c["skill"]
        terms = [(f"x|{nid}|{di}|{s}|{k}", 1) for nid in holders[k]]
        need = c["minimum"] + delta[c["date"], s, k]
        if di >= first and need > 0:
            row(terms, ">=", need, "H2")
        target = max(0, c["target"] + delta[c["date"], s, k])
        if W.get("optimal_coverage") and target > 0 and not (di >= first and target <= need):
            row(terms, ">=", target, "optimal_coverage", W["optimal_coverage"])

    # ---------------------------------------------------------------- succession
    forbidden = [tuple(p) for p in instance["rules"]["forbidden_successions"]]
    for nid in built.nurse_ids:
        last = history[nid]["last_shift"]
        if first == 0:
            for a, b in forbidden:
                if a == last:
                    row([(y[nid, 0, b], 1)], "<=", 0, "H3")
        for di in range(max(first - 1, 0), H - 1):
            for a, b in forbidden:
                row([(y[nid, di, a], 1), (y[nid, di + 1, b], 1)], "<=", 1, "H3")

    # ---------------------------------------------------------------- requests
    for r in active:
        if r["kind"] == "unavailability" and "UNAVAILABILITY" in hard:
            for d in r["dates"]:
                if day[d] >= first:
                    for s in r["shifts"]:
                        row([(y[r["nurse_id"], day[d], s], 1)], "<=", 0, "UNAVAILABILITY")
        elif r["kind"] == "preference" and W.get("preferences"):
            for d in r["dates"]:
                for s in r["shifts"]:
                    m.objective.append((y[r["nurse_id"], day[d], s], W["preferences"]))

    # ---------------------------------------------------------------- run lengths
    def runs(seq, on_is_one, carry, lo, hi, weight, group):
        """Penalise runs of `on` days. on_j = v_j (on_is_one) or 1 - v_j (off runs).

        carry: run length already open at the start (history). Mirrors the evaluator:
        one penalty per day beyond `hi`; (lo - L) when a run of length L < lo ends.
        """
        if not weight:
            return
        a, b = (0, 1) if on_is_one else (1, -1)

        def on_row(coef: dict[int, int], sense, rhs, wt):
            # sum_j coef_j * on_j  (sense)  rhs, with on_j = a + b * v_j
            row([(seq[j], b * c) for j, c in coef.items()], sense, rhs - a * sum(coef.values()), group, wt)

        if hi < H:                                           # maximum: window of hi+1 on-days
            for d in range(hi, H):
                on_row({j: 1 for j in range(d - hi, d + 1)}, "<=", hi, weight)
        if carry > 0:                                        # maximum, run continued from history
            for d in range(0, min(hi, H)):
                if carry + d + 1 > hi:
                    on_row({j: 1 for j in range(d + 1)}, "<=", d, weight)
        if lo <= 1:
            return
        if 0 < carry < lo:                                   # history run ends on day 0
            on_row({0: 1}, ">=", 1, weight * (lo - carry))
        for L in range(1, lo):                               # minimum: a run of exactly L ends
            for i in range(0, H - L):
                total = (carry + L) if i == 0 else L
                if total >= lo:
                    continue
                coef = {j: 1 for j in range(i, i + L)}
                coef[i + L] = -1
                if i > 0:
                    coef[i - 1] = -1
                on_row(coef, "<=", L - 1, weight * (lo - total))

    for n in instance["nurses"]:
        nid = n["nurse_id"]
        c = contracts[n["contract_id"]]
        h = history[nid]
        for s in shifts:
            carry = int(h["consecutive_same_shift"]) if h["last_shift"] == s else 0
            runs([y[nid, di, s] for di in range(H)], True, carry, int(stypes[s]["min_consecutive"]),
                 int(stypes[s]["max_consecutive"]), W.get("consecutive_same_shift", 0), "consecutive_same_shift")
        wseq = [w[nid, di] for di in range(H)]
        runs(wseq, True, int(h["consecutive_work"]), int(c["min_consecutive_work"]),
             int(c["max_consecutive_work"]), W.get("consecutive_work", 0), "consecutive_work")
        runs(wseq, False, int(h["consecutive_off"]), int(c["min_consecutive_off"]),
             int(c["max_consecutive_off"]), W.get("consecutive_off", 0), "consecutive_off")

        # weekends and totals
        wk = []
        for i, (sa, su) in enumerate(WEEKENDS):
            if su >= H:
                continue
            if c.get("complete_weekends") and W.get("complete_weekends"):
                row([(w[nid, sa], 1), (w[nid, su], -1)], "==", 0, "complete_weekends", W["complete_weekends"])
            v = m.add_var(f"wk|{nid}|{i}")
            row([(v, 1), (w[nid, sa], -1)], ">=", 0, "link")
            row([(v, 1), (w[nid, su], -1)], ">=", 0, "link")
            row([(v, 1), (w[nid, sa], -1), (w[nid, su], -1)], "<=", 0, "link")
            wk.append(v)
        if W.get("working_weekends"):
            row([(v, 1) for v in wk], "<=", int(c["max_working_weekends"]) - int(h["total_working_weekends"]),
                "working_weekends", W["working_weekends"])
        if W.get("total_assignments"):
            done = int(h["total_assignments"])
            row([(v, 1) for v in wseq], ">=", int(c["min_assignments"]) - done, "total_assignments", W["total_assignments"])
            row([(v, 1) for v in wseq], "<=", int(c["max_assignments"]) - done, "total_assignments", W["total_assignments"])

    # ---------------------------------------------------------------- changes
    if spec.problem == "rerostering" and previous_roster:
        change_terms, change_const = [], 0
        for nid in built.nurse_ids:
            for di in range(first, H):
                ps, pk = prev[nid, dates[di]]
                if ps == "OFF":
                    change_terms.append((w[nid, di], 1))
                else:
                    change_terms.append((f"x|{nid}|{di}|{ps}|{pk}", -1))
                    change_const += 1
        if W.get("changes"):
            m.objective += [(v, c * W["changes"]) for v, c in change_terms]
            built.const += change_const * W["changes"]
        cap = spec.options.change_cap
        if cap is not None:
            row(change_terms, "<=", cap.value - change_const, "change_cap")

    # ---------------------------------------------------------------- fairness option
    fair = spec.options.fairness
    if fair is not None:
        counts = {}
        if fair.target in ("night", "both") and "Night" in shifts:
            counts["night"] = {nid: [(y[nid, di, "Night"], 1) for di in range(H)] for nid in built.nurse_ids}
        if fair.target in ("weekend", "both"):
            counts["weekend"] = {nid: [(f"wk|{nid}|{i}", 1) for i in range(len(WEEKENDS)) if WEEKENDS[i][1] < H]
                                 for nid in built.nurse_ids}
        for tag, per_nurse in counts.items():
            hi = m.add_var(f"fair_hi|{tag}", 0, H)
            lo = m.add_var(f"fair_lo|{tag}", 0, H)
            for nid, terms in per_nurse.items():
                row([(hi, 1)] + [(v, -c) for v, c in terms], ">=", 0, "fairness")
                row([(lo, -1)] + terms, ">=", 0, "fairness")
            m.objective += [(hi, fair.weight), (lo, -fair.weight)]

    # ---------------------------------------------------------------- realistic scheduling tuning
    if realistic and has_obj:
        def _add_range_fairness(tag: str, per_nurse: dict[str, list[tuple[str, int]]], weight: int, hi_ub: int = H) -> None:
            if len(per_nurse) < 2 or weight <= 0:
                return
            hi_v = m.add_var(f"rfair_hi|{tag}", 0, hi_ub)
            lo_v = m.add_var(f"rfair_lo|{tag}", 0, hi_ub)
            for _, terms in per_nurse.items():
                if not terms:
                    continue
                row([(hi_v, 1)] + [(v, -c) for v, c in terms], ">=", 0, "realistic_fair")
                row([(lo_v, -1)] + terms, ">=", 0, "realistic_fair")
            m.objective += [(hi_v, weight), (lo_v, -weight)]

        if "Night" in shifts:
            for nid in built.nurse_ids:
                for di in range(H - 3):
                    if di + 3 >= first:
                        row([(y[nid, di + k, "Night"], 1) for k in range(4)], "<=", 3, "realistic_max3N", 500)
                for di in range(H - 2):
                    if di + 2 >= first:
                        if "Early" in shifts:
                            row([(y[nid, di, "Night"], 1), (y[nid, di + 2, "Early"], 1)], "<=", 1, "realistic_N_rec", 500)
                        if "Day" in shifts:
                            row([(y[nid, di, "Night"], 1), (y[nid, di + 2, "Day"], 1)], "<=", 1, "realistic_N_rec", 500)
                for di in range(first, H):
                    m.objective.append((y[nid, di, "Night"], 15))

        has_night_fair = fair is not None and fair.target in ("night", "both")
        has_weekend_fair = fair is not None and fair.target in ("weekend", "both")
        nurse_skilled = [n["nurse_id"] for n in instance["nurses"] if "Nurse" in n["skills"]]
        non_nurse = [n["nurse_id"] for n in instance["nurses"] if "Nurse" not in n["skills"]]

        if not has_night_fair and "Night" in shifts:
            _add_range_fairness(
                "night_nurse",
                {nid: [(y[nid, di, "Night"], 1) for di in range(H)] for nid in nurse_skilled},
                120,
            )

        for gname, nids, gshifts, gweight in (
            ("nurse", nurse_skilled, ("Early", "Day", "Late"), 35),
            ("care", non_nurse, ("Early", "Day"), 50),
        ):
            for s in gshifts:
                if s in shifts:
                    _add_range_fairness(
                        f"shift|{gname}|{s}",
                        {nid: [(y[nid, di, s], 1) for di in range(H)] for nid in nids},
                        gweight,
                    )

        wk_indices = [i for i in range(len(WEEKENDS)) if WEEKENDS[i][1] < H]
        if not has_weekend_fair and wk_indices:
            _add_range_fairness(
                "weekend",
                {nid: [(f"wk|{nid}|{i}", 1) for i in wk_indices] for nid in built.nurse_ids},
                80,
                hi_ub=len(wk_indices),
            )

        by_contract: dict[str, list[str]] = {}
        for n in instance["nurses"]:
            by_contract.setdefault(n["contract_id"], []).append(n["nurse_id"])
        for cid, nids in by_contract.items():
            _add_range_fairness(
                f"work|{cid}",
                {nid: [(w[nid, di], 1) for di in range(H)] for nid in nids},
                50,
            )

    return built


def decode(built: Built, values: dict[str, int]) -> list[dict]:
    roster = []
    for nid in built.nurse_ids:
        for di, d in enumerate(built.dates):
            hit = [(s, k) for v, s, k in built.x[nid, di] if values.get(v, 0) >= 1]
            s, k = hit[0] if hit else ("OFF", None)
            roster.append({"nurse_id": nid, "date": d, "shift": s, "skill": k})
    return roster


def objective_of(built: Built, roster: list[dict]) -> float:
    """Objective value of a given roster under the built model (no solver).

    Used to check that the model's objective equals the evaluator's cost.
    """
    m = built.model
    cell = _index(roster)
    val = {name: 0 for name in m.vars}
    for (nid, di), opts in built.x.items():
        got = cell.get((nid, built.dates[di]))
        for v, s, k in opts:
            val[v] = int(got == (s, k))
    for name in m.vars:
        p = name.split("|")
        if p[0] == "y":
            val[name] = sum(val[v] for v, s, _ in built.x[p[1], int(p[2])] if s == p[3])
        elif p[0] == "w":
            val[name] = sum(val[v] for v, _, _ in built.x[p[1], int(p[2])])
    for name in m.vars:
        p = name.split("|")
        if p[0] == "wk":
            sa, su = WEEKENDS[int(p[2])]
            val[name] = max(val[f"w|{p[1]}|{sa}"], val[f"w|{p[1]}|{su}"])
    fair_rows = [r for r in m.rows if r.group == "fairness"]
    for tag in ("night", "weekend"):
        hi, lo = f"fair_hi|{tag}", f"fair_lo|{tag}"
        if hi in m.vars:
            sums = [sum(val[v] * -c for v, c in r.terms if v != hi) for r in fair_rows
                    if any(v == hi for v, _ in r.terms)]
            val[hi], val[lo] = max(sums), min(sums)
    total = built.const + sum(val[v] * c for v, c in m.objective)
    for r in m.rows:
        if not r.soft:
            continue
        lhs = sum(val[v] * c for v, c in r.terms)
        gap = {"<=": max(0, lhs - r.rhs), ">=": max(0, r.rhs - lhs), "==": abs(lhs - r.rhs)}[r.sense]
        total += r.weight * gap
    return total
