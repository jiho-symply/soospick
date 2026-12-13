"""Small four-week ward for the free-typing tab: the user picks how many nurses of each type.

Everything else follows the INRC-II defaults of the data set (shift types, forbidden
successions, objective weights, the FullTime contract). Staffing needs are
set from the head count, then relaxed step by step until a roster exists (checked with CP-SAT
on the plain default model, so the agent always starts from a solvable ward).
"""
from __future__ import annotations

import uuid
from copy import deepcopy
from datetime import date, timedelta

from agent.inrc2_model import build_model
from agent.spec import default_spec
from data import load_instance
from data.instances import VERSION, days_between
from solvers import solve

START, DAYS = "2027-02-01", 28   # bench/evaluator.py scores four weeks
END = (date.fromisoformat(START) + timedelta(days=DAYS - 1)).isoformat()
WEEK = "월화수목금토일"

# Simplified nurse types -> INRC-II skills.
TYPES = {"책임": ["HeadNurse", "Nurse"], "일반": ["Nurse"], "보조": ["Caretaker"]}
TYPE_NOTE = {"책임": "책임간호사 (HeadNurse·Nurse 자격)", "일반": "일반간호사 (Nurse 자격)",
             "보조": "보조인력 (Caretaker 자격)"}


SHIFTS = ["Early", "Day", "Late", "Night"]


def _template() -> dict:
    """Shift labels, shift-type limits, rules, objective weights and contracts from the data set."""
    base = load_instance("inrc2_30n_28d")
    out = {k: deepcopy(base[k]) for k in ("shifts", "shift_types", "rules", "source_objective", "timezone")}
    out["contract"] = next(deepcopy(c) for c in base["contracts"] if c["contract_id"] == "FullTime")
    return out


def nurse_list(counts: dict[str, int]) -> list[dict]:
    out, k = [], 0
    for kind in TYPES:
        for _ in range(int(counts.get(kind, 0) or 0)):
            k += 1
            out.append({"nurse_id": f"N{k}", "name": f"간호사{k}", "type": kind,
                        "contract_id": "FullTime", "skills": list(TYPES[kind])})
    return out


def _coverage(nurses: list[dict], level: int) -> list[dict]:
    """Staffing rows. Higher levels ask for less (used only when level 0 has no roster)."""
    h = sum(n["type"] == "책임" for n in nurses)
    c = sum(n["type"] == "보조" for n in nurses)
    pool = sum(n["type"] in ("책임", "일반") for n in nurses)
    present = {k for n in nurses for k in n["skills"]}
    rows = []
    for d in days_between(START, END):
        weekend = date.fromisoformat(d).weekday() >= 5
        for s in SHIFTS:
            need = {}
            # Nurse skill: one per shift (fewer shifts at higher levels), two on weekday days if staffed
            nurse_min = 1 if (level < 2 or s in ("Day", "Night")) and not (level >= 3 and weekend and s != "Night") else 0
            nurse_target = 2 if (s == "Day" and not weekend and pool >= 7) else max(nurse_min, 1)
            need["Nurse"] = (nurse_min, nurse_target)
            # HeadNurse: one on weekday day shift
            head_min = 1 if (h and s == "Day" and not weekend and level < 1) else 0
            head_target = 1 if (h and s == "Day" and (not weekend or h >= 3)) else 0
            need["HeadNurse"] = (head_min, head_target)
            # Caretaker: one on weekday day shift if there are at least two
            care_min = 1 if (c >= 2 and s == "Day" and not weekend and level < 1) else 0
            care_target = 1 if (c and s in ("Early", "Day")) else 0
            need["Caretaker"] = (care_min, care_target)
            for skill, (lo, hi) in need.items():
                if skill not in present:
                    continue
                rows.append({"date": d, "shift": s, "skill": skill, "minimum": lo, "target": max(lo, hi)})
    return rows


def _instance(nurses: list[dict], coverage: list[dict], tag: str) -> dict:
    t = _template()
    return {
        "schema_version": VERSION, "instance_id": f"demo_ward_{tag}", "start_date": START, "end_date": END,
        "horizon_days": DAYS, "timezone": t["timezone"],
        "provenance": {"type": "demo_custom", "note": "데모용 사용자 구성 병동 (INRC-II 기본 규칙)"},
        "nurses": [{k: n[k] for k in ("nurse_id", "contract_id", "skills", "name")} for n in nurses],
        "skills": [s for s in ("HeadNurse", "Nurse", "Caretaker") if any(s in n["skills"] for n in nurses)],
        "shifts": t["shifts"], "shift_types": t["shift_types"], "contracts": [t["contract"]],
        "coverage": coverage,
        "calendar_mapping": [{"date": d, "week_position": i // 7} for i, d in enumerate(days_between(START, END))],
        "history": [{"nurse_id": n["nurse_id"], "total_assignments": 0, "total_working_weekends": 0,
                     "last_shift": "OFF", "consecutive_same_shift": 0, "consecutive_work": 0,
                     "consecutive_off": 2} for n in nurses],
        "rules": t["rules"], "source_objective": t["source_objective"], "initial_requests": [],
    }


def _solvable(inst: dict, seconds: float = 4.0) -> bool:
    spec = default_spec(inst, "rostering", [])
    spec.objective = {k: 0 for k in spec.objective}      # feasibility only: stops at the first roster
    built = build_model(inst, [], spec)
    return solve(built.model, "cpsat", seconds).status in ("OPTIMAL", "FEASIBLE")


def build_ward(counts: dict[str, int]) -> tuple[dict | None, str]:
    """Return (instance, note). The instance is None when even the lightest staffing has no roster."""
    nurses = nurse_list(counts)
    pool = sum(n["type"] in ("책임", "일반") for n in nurses)
    if pool < 3:
        return None, "책임·일반 간호사를 합쳐 3명 이상 두어야 매일 근무를 채울 수 있습니다."
    tag = uuid.uuid4().hex[:6]
    for level in range(4):
        inst = _instance(nurses, _coverage(nurses, level), tag)
        if _solvable(inst):
            note = "" if level == 0 else f"인원이 적어 필요 인원을 {level}단계 낮췄습니다."
            return inst, note
    return None, "이 인원으로는 필요 인원을 최소로 낮춰도 근무표가 나오지 않습니다. 간호사를 늘려 주세요."


def type_of(inst: dict, nurse_id: str) -> str:
    skills = next(n["skills"] for n in inst["nurses"] if n["nurse_id"] == nurse_id)
    return next((k for k, v in TYPES.items() if v == skills), "")


def ward_md(inst: dict, note: str = "") -> str:
    names = " · ".join(f"{n['name']}({type_of(inst, n['nurse_id'])})" for n in inst["nurses"])
    table =["| 필요 인원 (최소/목표) | " + " | ".join(SHIFTS) + " |", "|---|" + "---|" * len(SHIFTS)]
    for part in ("평일", "주말"):
        cells = []
        for s in SHIFTS:
            rows = [r for r in inst["coverage"] if r["shift"] == s
                    and (date.fromisoformat(r["date"]).weekday() >= 5) == (part == "주말")]
            first = rows[0]["date"]
            day = [r for r in rows if r["date"] == first]
            lo = sum(r["minimum"] for r in day)
            hi = sum(r["target"] for r in day)
            cells.append(f"{lo}/{hi}")
        table.append(f"| {part} | " + " | ".join(cells) + " |")
    lines = [f"**병동** {len(inst['nurses'])}명 · {START} – {END} (4주) · 4교대 (Early/Day/Late/Night)",
             names, "\n".join(table),
             "<small>계약: 4주 15–22회 근무, 연속 근무 3–5일, 주말 근무 2회 이하 (위반 시 soft 비용). "
             "금지 근무 전환·하루 한 근무·최소 인원·필수 자격은 반드시 지킵니다.</small>"]
    if note:
        lines.insert(1, f"⚠️ {note}")
    return "\n\n".join(lines)


def _day(d: int) -> str:
    dd = date.fromisoformat(START) + timedelta(days=d - 1)
    return f"{d}일({WEEK[dd.weekday()]})"


def suggestions(inst: dict) -> list[tuple[str, str, str]]:
    """(label, speaker nurse_id or 'head_nurse', text) - three to five quick requests for this ward."""
    nurses = inst["nurses"]
    regular = [n for n in nurses if "Nurse" in n["skills"]]
    out = []
    if regular:
        a = regular[min(2, len(regular) - 1)]
        out.append((a["nurse_id"], f"{_day(8)}은 가능하면 쉬고 싶어요."))
    if len(regular) >= 2:
        b = regular[min(3, len(regular) - 1)]
        out.append((b["nurse_id"], f"{_day(6)}과 {_day(7)} 나이트 근무는 가급적 피하고 싶어요."))
    if len(nurses) >= 2:
        sick = nurses[min(4, len(nurses) - 1)]
        out.append(("head_nurse", f"{sick['name']} 선생님이 10일부터 사흘간 병가입니다. 모든 근무에서 빼 주세요."))
    out.append(("head_nurse", f"{_day(12)} 나이트에 Nurse 자격 인원을 1명 늘려 주세요."))
    out.append(("head_nurse", "나이트 근무가 한 사람에게 몰리지 않게 해 주세요."))
    name = {n["nurse_id"]: n["name"] for n in nurses}
    return [(f"{'수간호사' if sp == 'head_nurse' else name[sp]}: {text}", sp, text) for sp, text in out[:5]]


def observe(inst: dict, requests: list[dict], as_of: str, current_roster: list | None = None,
            new_ids: set | None = None) -> dict:
    """Agent input for this ward, in the shape data.get_observation returns."""
    visible = [dict(r) for r in requests if r["received_on"] <= as_of]
    current = [{k: r.get(k) for k in ("nurse_id", "date", "shift", "skill")} for r in current_roster or []]
    new_ids = new_ids or set()
    return {"schema_version": VERSION, "instance": deepcopy(inst), "as_of": as_of, "requests": visible,
            "new_events": [{"event_id": r["request_id"], "announced_on": r["received_on"], "message": dict(r)}
                           for r in visible if r["request_id"] in new_ids and r["received_on"] == as_of],
            "current_roster": current, "fixed_assignments": [r for r in current if r["date"] < as_of],
            "modifiable_dates": days_between(as_of, END)}
