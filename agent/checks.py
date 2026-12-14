"""Code-side checks: request validation, pre-solve shortage check, roster review, diagnosis.

None of these call an LLM. They decide what the router does next.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from data import normalize_requests, validate_roster
from data.instances import days_between

SOFT_KINDS = ("preference", "planning_instruction")
SOFT_WISH_MARKERS = ("희망 사항", "희망사항", "선호", "되도록", "가능하면", "가급적")
HARD_SIGNAL_MARKERS = ("병가", "휴가", "결근", "확정", "출근 불가", "근무 불가", "출근할 수 없", "증원", "감원", "취소")


def base_id(record_id: str, raw_ids: set[str]) -> str | None:
    """Raw request a draft record belongs to: same ID, or '<ID>-2' style for split requests."""
    if record_id in raw_ids:
        return record_id
    head, _, suffix = str(record_id).rpartition("-")
    return head if head in raw_ids and re.fullmatch(r"(?:[2-9]|[1-9]\d+)", suffix) else None


def demo_ambiguity(raw: dict) -> str | None:
    """Catch explicit ambiguities before a model can guess a valid-looking value."""
    text = raw["text"]
    answers = " ".join(qa["answer"] for qa in raw.get("clarifications", []))
    if re.search(r"(?<![a-z])[DE](?![a-z])|(?<!\w)주간", text, re.I) and not re.search(
        r"Early|Day|Late|Night|얼리|데이|이브닝|레이트|나이트|야간", text + " " + answers, re.I
    ) and not re.search(r"종일|하루 전체|모든 근무", answers):
        return "어느 근무조인가요? 얼리(Early), 데이(Day), 이브닝(Late), 나이트(Night) 중에서 알려 주세요."
    if "그날" in text and not answers and not re.search(r"\d일|오늘|내일|모레|[월화수목금토일]요일", text):
        return "‘그날’은 며칠인가요? 예를 들어 ‘15일’처럼 알려 주세요."
    return None


def demo_question(problems: list[str], inst: dict) -> str | None:
    """Ask about user-supplied values. Retry schema mistakes without involving the user."""
    prompts = {
        "missing_nurse_id": "어느 간호사의 요청인가요? 이름이나 ID를 알려 주세요.",
        "invalid_nurse": "병동 명단에 있는 간호사 이름이나 ID를 알려 주세요.",
        "ambiguous_shift": "정확한 근무조를 알려 주세요. 얼리, 데이, 이브닝, 나이트 중 어느 쪽인가요?",
        "missing_shifts": "어느 근무조인가요? 종일 휴무라면 '하루 전체'라고 알려 주세요.",
        "missing_target_request_id": "변경하거나 취소할 요청 번호를 알려 주세요.",
        "missing_replacement": "기존 요청을 어떤 내용으로 바꿀까요?",
        "missing_strength": "반드시 근무할 수 없는 날인가요, 가능하면 피하고 싶은 날인가요?",
        "missing_skill": f"어떤 자격의 인원인가요? ({', '.join(inst['skills'])})",
    }
    for problem in problems:
        code = problem.partition(":")[0]
        if code in ("missing_date", "missing_dates", "date_out_of_month", "invalid_date"):
            return f"어느 날짜인가요? {inst['start_date']}부터 {inst['end_date']} 사이로 알려 주세요."
        if code in prompts:
            return prompts[code]
    return None


def check_drafts(raw: dict, drafts: list[dict], instance: dict) -> tuple[str, list[dict], list[str]]:
    """Validate the LLM drafts for one raw request with its own context.

    Returns (status, records, problems); status is ok / UNCLEAR / INVALID.
    """
    if not drafts:
        return "INVALID", [], ["이 요청에 대한 레코드가 없습니다."]
    ctx = {"instance": instance, "received_on": raw["received_on"], "speaker": raw.get("speaker")}
    result = normalize_requests(drafts, ctx)
    problems = [f"{p['code']}: {p['message']}" for p in result["issues"] + result["clarifications"]]
    if result["status"] == "ok":
        return "ok", result["requests"], []
    return ("UNCLEAR" if result["status"] == "needs_clarification" else "INVALID"), [], problems


def droppable(drafts: list[dict], raw: dict | None = None) -> bool:
    """Only soft wishes and planning instructions may be left out after the retry limit."""
    if drafts:
        return all(d.get("kind") in SOFT_KINDS for d in drafts)
    text = (raw or {}).get("text") or ""
    return any(m in text for m in SOFT_WISH_MARKERS) and not any(m in text for m in HARD_SIGNAL_MARKERS)


# --------------------------------------------------------------------------- pre-solve check
def _max_matching(slots: list[tuple[str, str]], nurses: dict[str, set[tuple[str, str]]]) -> int:
    """Largest number of demand slots filled with one nurse per slot (Kuhn's algorithm)."""
    owner = [None] * len(slots)
    can = {nid: [i for i, sl in enumerate(slots) if sl in ok] for nid, ok in nurses.items()}

    def augment(nid, seen):
        for i in can[nid]:
            if i in seen:
                continue
            seen.add(i)
            if owner[i] is None or augment(owner[i], seen):
                owner[i] = nid
                return True
        return False

    return sum(augment(nid, set()) for nid in can)


def check_shortage(instance: dict, active: list[dict], *, as_of: str | None,
                   previous_roster: list[dict] | None) -> list[dict]:
    """Days whose minimum staffing cannot be met by the nurses still available.

    Checks each modifiable day on its own: skill holders, approved unavailability and the
    forbidden successions from a fixed previous day. An empty list does not prove
    feasibility; the solver decides that.
    """
    dates = days_between(instance["start_date"], instance["end_date"])
    first = dates.index(as_of) if as_of and previous_roster else 0
    shifts = [s["shift_id"] for s in instance["shift_types"]]
    forbidden = {tuple(p) for p in instance["rules"]["forbidden_successions"]}
    delta, off = Counter(), defaultdict(set)
    for r in active:
        if r["kind"] == "coverage_change":
            for d in r["dates"]:
                for s in r["shifts"]:
                    delta[d, s, r["skill"]] += r["delta"]
        elif r["kind"] == "unavailability":
            for d in r["dates"]:
                off[r["nurse_id"], d] |= set(r["shifts"])
    before = {h["nurse_id"]: h["last_shift"] for h in instance["history"]}
    if first > 0:
        before = {r["nurse_id"]: r["shift"] for r in previous_roster if r["date"] == dates[first - 1]}
    need = defaultdict(Counter)
    for c in instance["coverage"]:
        req = c["minimum"] + delta[c["date"], c["shift"], c["skill"]]
        if req > 0 and dates.index(c["date"]) >= first:
            need[c["date"]][c["shift"], c["skill"]] += req
    found = []
    for di in range(first, len(dates)):
        d = dates[di]
        if not need[d]:
            continue
        able = {}
        for n in instance["nurses"]:
            ok = set()
            for s in shifts:
                if s in off[n["nurse_id"], d]:
                    continue
                if di == first and (before.get(n["nurse_id"]), s) in forbidden:
                    continue
                ok |= {(s, k) for k in n["skills"]}
            able[n["nurse_id"]] = ok
        lacks = []
        for (s, k), req in sorted(need[d].items()):
            have = sum(1 for ok in able.values() if (s, k) in ok)
            if have < req:
                lacks.append({"shift": s, "skill": k, "required": req, "available": have})
        total = sum(need[d].values())
        filled = None if lacks else _max_matching(
            [key for key, req in need[d].items() for _ in range(req)], able)
        if lacks or filled < total:
            causes = sorted({r["request_id"] for r in active if r["kind"] in ("unavailability", "coverage_change")
                             and d in r["dates"]})
            found.append({"date": d, "lacks": lacks, "required_total": total,
                          "assignable": filled, "related_requests": causes})
    return found


# --------------------------------------------------------------------------- review
def review(roster: list[dict], instance: dict, records: list[dict], *,
           previous_roster: list[dict] | None, as_of: str | None) -> dict:
    """Check the solver's roster against the original rules, apart from the solver model."""
    report = validate_roster(roster, instance, previous_roster=previous_roster, as_of=as_of, requests=records)
    out = {"valid": report["valid"], "errors": report["errors"][:10]}
    if report["valid"]:
        from bench.evaluator import evaluate_roster   # same cost formula as the benchmark
        ev = evaluate_roster(roster, instance, previous_roster=previous_roster, as_of=as_of,
                             expected_requests=records)
        out.update({k: ev.get(k) for k in ("soft_total", "changes_from_base", "night_std", "weekend_std",
                                            "night_spread", "max_consec_night", "n_1off_ed_count", "one_day_off_count")})
        out["soft_terms"] = {k: v for k, v in ev.items() if k[:2] in ("s1", "s2", "s3", "s4", "s5", "s6", "s7") and v}
    return out


def describe_shortage(found: list[dict]) -> str:
    lines = []
    for f in found[:5]:
        if f["lacks"]:
            parts = ", ".join(f"{x['shift']}/{x['skill']} 필요 {x['required']}명·가능 {x['available']}명" for x in f["lacks"])
        else:
            parts = f"하루 최소 인원 {f['required_total']}명 중 {f['assignable']}명만 배정 가능"
        rel = f" (관련 요청: {', '.join(f['related_requests'])})" if f["related_requests"] else ""
        lines.append(f"- {f['date']}: {parts}{rel}")
    if len(found) > 5:
        lines.append(f"- 외 {len(found) - 5}일")
    return "\n".join(lines)
