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
            note = "" if level == 0 else "인원이 적어 근무별 필요 인원을 낮췄습니다."
            return inst, note
    return None, "이 인원으로는 필요 인원을 최소로 낮춰도 근무표가 나오지 않습니다. 간호사를 늘려 주세요."


def type_of(inst: dict, nurse_id: str) -> str:
    skills = next(n["skills"] for n in inst["nurses"] if n["nurse_id"] == nurse_id)
    return next((k for k, v in TYPES.items() if v == skills), "")


def ward_md(inst: dict, note: str = "") -> str:
    """Two short lines: size and period, then which names have which role."""
    runs, last = [], None
    for n in inst["nurses"]:
        kind = type_of(inst, n["nurse_id"])
        if runs and kind == last:
            runs[-1][2] = n["name"].removeprefix("간호사")
        else:
            runs.append([kind, n["name"].removeprefix("간호사"), None])
        last = kind
    count = {k: sum(type_of(inst, n["nurse_id"]) == k for n in inst["nurses"]) for k in TYPES}
    who = ", ".join(f"간호사{a}" + (f"–{b}" if b else "") + f" {k}" for k, a, b in runs)
    head = (f"**간호사 {len(inst['nurses'])}명** (" + " · ".join(f"{k} {v}" for k, v in count.items() if v)
            + ") · 2/1부터 4주 · 4교대")
    lines = [head, f"<small>{who} · 나머지 규칙은 INRC-II 기본값</small>"]
    if note:
        lines.append(f"<small>⚠️ {note}</small>")
    return "\n\n".join(lines)


def _day(d: int) -> str:
    dd = date.fromisoformat(START) + timedelta(days=d - 1)
    return f"{d}일({WEEK[dd.weekday()]})"


def _md(d: date) -> str:
    return f"{d.month}/{d.day}"


def _picker(people: list[dict]):
    """Pick people by position, falling back to someone not used yet when the ward is small."""
    used: set[str] = set()

    def pick(i: int) -> dict | None:
        order = people[min(i, len(people) - 1):] + people if people else []
        hit = next((n for n in order if n["nurse_id"] not in used), None)
        if hit:
            used.add(hit["nurse_id"])
        return hit
    return pick


def suggestions(inst: dict) -> list[tuple[str, str, str]]:
    """(short label, speaker nurse_id or 'head_nurse', text) for the first roster of the month."""
    nurses = inst["nurses"]
    pick = _picker([n for n in nurses if "Nurse" in n["skills"]])
    aides = [n for n in nurses if "Caretaker" in n["skills"]]
    out = []
    if a := pick(2):
        out.append((f"{a['name']} · 8일 휴무 희망", a["nurse_id"], f"{_day(8)}은 가능하면 쉬고 싶어요."))
    if b := pick(3):
        out.append((f"{b['name']} · 6–7일 나이트 피하기", b["nurse_id"],
                    f"{_day(6)}과 {_day(7)} 나이트 근무는 가급적 피하고 싶어요."))
    if c := pick(4):
        out.append((f"{c['name']} · 15–17일 휴가", "head_nurse",
                    f"{c['name']} 선생님 15~17일 연차 휴가가 승인됐습니다. 근무에서 빼 주세요."))
    if d := pick(5):
        out.append((f"{d['name']} · 22–24일 이브닝 피하기", d["nurse_id"],
                    "22일부터 24일까지 저녁 수업이 있어서 가능하면 이브닝 근무는 빼 주세요."))
    if e := pick(6):
        out.append((f"{e['name']} · 13–14일 주말 휴무 희망", e["nurse_id"],
                    f"{_day(13)}과 {_day(14)}은 가족 행사가 있어 가능하면 쉬고 싶어요."))
    if f := pick(1):
        out.append((f"{f['name']} · 25일 교육(근무 불가)", f["nurse_id"],
                    f"{_day(25)}은 병원 지정 외부 교육이라 근무할 수 없습니다."))
    if aides:
        g = aides[0]
        out.append((f"{g['name']} · 2–5일 얼리 피하기", g["nurse_id"],
                    "2일부터 5일까지 아이 등원 때문에 가능하면 얼리 근무는 피하고 싶어요."))
    out += [("12일 나이트 Nurse +1명", "head_nurse", f"{_day(12)} 나이트에 Nurse 자격 인원을 1명 늘려 주세요."),
            ("나이트 고르게 나누기", "head_nurse", "나이트 근무가 한 사람에게 몰리지 않게 해 주세요."),
            ("주말 근무 고르게 나누기", "head_nurse", "주말 근무도 특정 간호사에게 몰리지 않게 고르게 나눠 주세요."),
            ("희망 휴무 최대한 반영", "head_nurse", "이번 달은 간호사들의 희망 휴무를 최대한 들어주세요.")]
    return out


def replan_suggestions(inst: dict, roster: list[dict], as_of: str) -> list[tuple[str, str, str]]:
    """Requests that make sense in the middle of the month, built from the adopted roster.

    The people named actually work on the days involved, so each request changes something.
    """
    d0, end = date.fromisoformat(as_of), date.fromisoformat(END)
    left = (end - d0).days + 1
    # regular nurses first: taking a charge nurse or an aide out is more likely to leave a shift short
    names = {n["nurse_id"]: n["name"] for n in sorted(inst["nurses"], key=lambda n: n["skills"] != ["Nurse"])}
    shift_on = {(r["nurse_id"], r["date"]): r["shift"] for r in roster}
    used: set[str] = set()

    def working(d: date, shift: str | None = None) -> str | None:
        for nid in names:
            s = shift_on.get((nid, d.isoformat()))
            if s and nid not in used and (shift is None or s == shift):
                used.add(nid)
                return nid
        return None

    out = []
    if nid := working(d0):
        span = min(3, left)
        last = d0 + timedelta(days=span - 1)
        when = "오늘" if span == 1 else f"오늘부터 {({2: '이틀', 3: '사흘'})[span]}간"
        out.append((f"{names[nid]} 병가 · {_md(d0)}" + (f"–{_md(last)}" if span > 1 else ""), "head_nurse",
                    f"{names[nid]} 선생님이 {when} 병가입니다. 모든 근무에서 빼 주세요."))
    if left >= 2 and (nid := working(d0 + timedelta(days=1))):
        out.append((f"{names[nid]} · 내일({_md(d0 + timedelta(days=1))}) 긴급 휴가", nid,
                    "내일 집안에 급한 일이 생겨서 근무가 어렵습니다. 죄송합니다."))
    for k in range(2, left):
        d = d0 + timedelta(days=k)
        if nid := working(d, "Night"):
            out.append((f"{names[nid]} · {d.day}일 나이트 빼기 희망", nid,
                        f"{_day(d.day)} 나이트는 가능하면 빼 주실 수 있을까요?"))
            break
    busy = min(d0 + timedelta(days=3), end)
    out += [(f"{busy.day}일 데이 Nurse +1명", "head_nurse",
             f"환자가 늘어서 {_day(busy.day)} 데이에 Nurse 자격 인원을 1명 늘려 주세요."),
            ("바뀌는 칸 8칸 이내", "head_nurse", "이미 공지한 근무표라 바뀌는 칸은 8칸 이내로 해 주세요."),
            ("기존 표 최대한 유지", "head_nurse", "기존 근무표에서 가능한 한 적게 바꿔 주세요.")]
    return out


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
