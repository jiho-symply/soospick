"""Code-side checks: request validation, pre-solve shortage check, roster review, diagnosis.

None of these call an LLM. They decide what the router does next.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from data import normalize_requests, validate_roster
from data.instances import days_between

SOFT_KINDS = ("preference", "planning_instruction")


def base_id(record_id: str, raw_ids: set[str]) -> str | None:
    """Raw request a draft record belongs to: same ID, or '<ID>-2' style for split requests."""
    if record_id in raw_ids:
        return record_id
    head = str(record_id).rsplit("-", 1)[0]
    return head if head in raw_ids else None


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


def droppable(drafts: list[dict]) -> bool:
    """Only soft wishes and planning instructions may be left out after the retry limit."""
    kinds = {d.get("kind") for d in drafts}
    return bool(kinds) and kinds <= set(SOFT_KINDS)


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
        slots = [key for key, req in need[d].items() for _ in range(req)]
        filled = _max_matching(slots, able) if not lacks else None
        if lacks or filled < len(slots):
            causes = sorted({r["request_id"] for r in active if r["kind"] in ("unavailability", "coverage_change")
                             and d in r["dates"]})
            found.append({"date": d, "lacks": lacks, "required_total": len(slots),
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
        out.update({k: ev.get(k) for k in ("soft_total", "changes_from_base", "night_std", "weekend_std")})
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
