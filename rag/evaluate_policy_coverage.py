"""Demonstrate a retrieved synthetic staffing rule on the team's hard model rows."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

from agent.inrc2_model import build_model, decode
from agent.spec import default_spec
from data import load_instance, normalize_requests, resolve_requests, validate_roster
from data.instances import days_between

from .policies import NIGHT_HEAD_NURSE_MINIMUM, retrieve_policy


QUESTION = "이번 주말 나이트요. 책임간호사 몇 명 있어야 해요?"
SKILL = "HeadNurse"
SHIFT = "Night"
DAYS = ("2027-02-19", "2027-02-20", "2027-02-21", "2027-02-22")


def solve_hard_rows(built):
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix

    variables = list(built.model.vars)
    column = {name: i for i, name in enumerate(variables)}
    rows = [row for row in built.model.rows if not row.soft]
    row_ids, col_ids, coefficients = [], [], []
    for i, row in enumerate(rows):
        for name, coefficient in row.terms:
            row_ids.append(i)
            col_ids.append(column[name])
            coefficients.append(coefficient)
    matrix = coo_matrix((coefficients, (row_ids, col_ids)),
                        shape=(len(rows), len(variables))).tocsc()
    constraints = LinearConstraint(
        matrix,
        [row.rhs if row.sense in (">=", "==") else -np.inf for row in rows],
        [row.rhs if row.sense in ("<=", "==") else np.inf for row in rows],
    )
    bounds = Bounds([v.lb for v in built.model.vars.values()],
                    [v.ub for v in built.model.vars.values()])
    # Avoid extra assignments so that the demonstrated coverage is easy to read.
    solved = milp([int(name.startswith("x|")) for name in variables], constraints=constraints,
                  bounds=bounds, integrality=np.ones(len(variables)), options={"time_limit": 20})
    if solved.status == 2:
        return "infeasible", None
    if solved.status != 0:
        raise RuntimeError(solved.message)
    values = {name: int(round(value)) for name, value in zip(variables, solved.x)}
    return "feasible", decode(built, values)


def demo_instance():
    instance = deepcopy(load_instance("inrc2_30n_28d"))
    roster_staff = {"HN_0", "HN_1", "NU_4", "NU_5"}
    instance["nurses"] = [n for n in instance["nurses"] if n["nurse_id"] in roster_staff]
    instance["history"] = [h for h in instance["history"] if h["nurse_id"] in roster_staff]
    skilled = {n["nurse_id"] for n in instance["nurses"] if SKILL in n["skills"]}
    if skilled != {"HN_0", "HN_1"} or len(instance["nurses"]) != len(roster_staff):
        raise RuntimeError("Demo expects two qualified and two other nurses")
    instance["coverage"] = [
        {"date": day, "shift": SHIFT, "skill": SKILL, "minimum": 1, "target": 1} for day in DAYS
    ]
    previous = []
    for nurse in sorted(roster_staff):
        for day in days_between(instance["start_date"], instance["end_date"]):
            assigned = nurse == "HN_0" and day in DAYS
            previous.append({"nurse_id": nurse, "date": day, "shift": SHIFT if assigned else "OFF",
                             "skill": SKILL if assigned else None})
    if not validate_roster(previous, instance)["valid"]:
        raise RuntimeError("Reference roster fails the baseline validator")
    return instance, previous


def run():
    instance, previous = demo_instance()
    arms = []
    for label, observed_on, days, absent, expected_minimum, expected_status in (
        ("before_notice_with_absence", "2027-02-17", (DAYS[1],), True, [1], "feasible"),
        ("after_notice_with_absence", "2027-02-18", (DAYS[1],), True, [2], "infeasible"),
        ("after_notice_both_available", "2027-02-18", (DAYS[1],), False, [2], "feasible"),
        ("before_during_after", "2027-02-19", DAYS, False, [1, 2, 2, 1], "feasible"),
    ):
        requests = []
        evidence = []
        for day in days:
            hits = retrieve_policy(QUESTION, hospital_id="HANA", rule_key=NIGHT_HEAD_NURSE_MINIMUM,
                                   observed_on=observed_on, applies_on=day)["hits"]
            if len(hits) != 1:
                raise RuntimeError(f"Expected one admissible staffing clause for {day}")
            hit = hits[0]
            evidence.append({"date": day, "id": hit["id"], "minimum": hit["minimum"],
                             "clause_sha256": hit["source"]["clause_sha256"]})
            baseline = next(row["minimum"] for row in instance["coverage"] if row["date"] == day)
            delta = hit["minimum"] - baseline
            if delta:
                # Explicit test handoff. The live Agent does not call this function.
                requests.append({"request_id": f"policy-{day}", "kind": "coverage_change",
                                 "dates": [day], "shifts": [SHIFT], "skill": SKILL, "delta": delta})
        if [row["minimum"] for row in evidence] != expected_minimum:
            raise AssertionError(evidence)
        if absent:
            requests.append({"request_id": "absence", "kind": "unavailability",
                             "nurse_id": "HN_1", "dates": list(days), "shifts": [SHIFT], "strength": "hard"})
        normalized = normalize_requests(requests, {"instance": instance})
        if normalized["status"] != "ok":
            raise RuntimeError(normalized)
        active = resolve_requests(normalized["requests"])
        spec = default_spec(instance, "rerostering", active)
        as_of = min(days)
        built = build_model(instance, active, spec, previous_roster=previous, as_of=as_of)
        status, roster = solve_hard_rows(built)
        if status != expected_status:
            raise AssertionError((label, status))
        checked = None if roster is None else validate_roster(
            roster, instance, previous_roster=previous, as_of=as_of, requests=active)
        assigned = None if roster is None else {
            day: [row["nurse_id"] for row in roster
                  if (row["date"], row["shift"], row["skill"]) == (day, SHIFT, SKILL)]
            for day in days
        }
        if roster is not None and (not checked["valid"]
                                   or [len(assigned[day]) for day in days] != expected_minimum):
            raise AssertionError((checked, assigned))
        arms.append({"case": label, "query": QUESTION, "observed_on": observed_on,
                     "evidence": evidence, "active": active, "solver_status": status,
                     "verified_roster": checked, "assigned": assigned})
    return {"scope": "Synthetic fixture, explicit handoff, hard feasibility and roster validation",
            "shift": SHIFT, "skill": SKILL, "cases": arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path("outputs/rag_v4_temporary_policy/coverage.json"))
    args = parser.parse_args()
    result = json.dumps(run(), ensure_ascii=False, indent=2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
