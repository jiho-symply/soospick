"""Normalize structured interpretations, never infer meaning from raw sentences."""

from copy import deepcopy
from datetime import date, timedelta

from .instances import work_shifts


class _Problem(Exception):
    def __init__(self, code, message, clarify=False):
        self.code, self.message, self.clarify = code, message, clarify


def _missing(field):
    raise _Problem("missing_" + field, "%s을(를) 확인해야 합니다." % field, True)


def _date_value(value, instance, context):
    if value is None or value == "" or value == "그날":
        _missing("date")
    try:
        if type(value) is int:
            first = date.fromisoformat(instance["start_date"])
            result = date(first.year, first.month, value)
        elif isinstance(value, str) and value in ("오늘", "내일", "today", "tomorrow"):
            reference = context.get("received_on") or context.get("as_of")
            if not reference:
                _missing("reference_date")
            result = date.fromisoformat(reference) + timedelta(days=value in ("내일", "tomorrow"))
        elif isinstance(value, str) and len(value) == 10:
            result = date.fromisoformat(value)
            if result.isoformat() != value:
                raise ValueError()
        else:
            raise ValueError()
    except (TypeError, ValueError):
        raise _Problem("invalid_date", "존재하는 날짜 또는 이 달의 일자를 입력하세요: %r" % value)
    if not instance["start_date"] <= result.isoformat() <= instance["end_date"]:
        raise _Problem("date_out_of_month", "이 인스턴스의 월을 벗어난 날짜입니다.")
    return result.isoformat()


def _one(parsed, instance, context, nested_id=None):
    if not isinstance(parsed, dict):
        raise _Problem("invalid_request", "자연어 문장이 아닌 구조화 요청 dict가 필요합니다.")
    request_id = nested_id or parsed.get("request_id")
    if request_id is None or request_id == "":
        _missing("request_id")
    if not isinstance(request_id, str):
        raise _Problem("invalid_request_id", "request_id는 문자열이어야 합니다.")
    kind = parsed.get("kind")
    if kind is None:
        _missing("kind")
    allowed = ("planning_instruction", "unavailability", "preference", "coverage_change", "replace", "cancel")
    if kind not in allowed:
        raise _Problem("unsupported_kind", "지원하지 않는 요청 종류: %r" % kind, True)
    result = {"request_id": request_id, "kind": kind}
    if kind in ("replace", "cancel"):
        target = parsed.get("target_request_id")
        if target is None or target == "":
            _missing("target_request_id")
        if not isinstance(target, str) or target == request_id:
            raise _Problem("invalid_target", "변경·취소 대상은 다른 요청의 ID여야 합니다.")
        result["target_request_id"] = target
        if kind == "replace":
            replacement = parsed.get("replacement")
            if replacement is None:
                _missing("replacement")
            replacement = _one(replacement, instance, context, nested_id=request_id)
            if replacement["kind"] not in ("preference", "unavailability"):
                raise _Problem("invalid_replacement", "교체 내용은 선호 또는 근무 불가 요청이어야 합니다.")
            result["replacement"] = replacement
        return result
    if kind == "planning_instruction":
        refs = parsed.get("policy_refs")
        if not refs:
            _missing("policy_refs")
        known = set(instance["rules"]) | {"coverage", "contracts", "shift_types", "source_objective"}
        if not isinstance(refs, list) or any(not isinstance(x, str) or x not in known for x in refs):
            raise _Problem("invalid_policy_ref", "인스턴스에 존재하는 규칙만 참조할 수 있습니다.")
        result["policy_refs"] = list(dict.fromkeys(refs))
        return result
    raw_dates = parsed.get("dates")
    if raw_dates is None or raw_dates == []:
        _missing("dates")
    if not isinstance(raw_dates, list):
        raise _Problem("invalid_dates", "dates는 날짜 리스트여야 합니다.")
    result["dates"] = sorted({_date_value(x, instance, context) for x in raw_dates})
    shifts = parsed.get("shifts")
    if shifts is None or shifts == []:
        _missing("shifts")
    if not isinstance(shifts, list):
        raise _Problem("invalid_shifts", "shifts는 근무조 리스트여야 합니다.")
    canonical_shifts = set()
    shift_ids = work_shifts(instance)
    aliases = {s.lower(): s for s in shift_ids}
    aliases.update({s["label"].lower(): s["shift_id"] for s in instance["shifts"] if s["shift_id"] != "OFF"})
    if "Night" in shift_ids:
        aliases.update({"야간": "Night", "n": "Night"})
    if "Late" in shift_ids:
        aliases["레이트"] = "Late"
    for value in shifts:
        key = value.strip() if isinstance(value, str) else None
        if key in ("D", "E", "주간"):
            raise _Problem("ambiguous_shift", "원본 Early/Day/Late를 구분해 근무조를 명시하세요.", True)
        canonical = aliases.get(key.lower()) if key else None
        if canonical is None:
            raise _Problem("invalid_shift", "지원하지 않는 근무조: %r" % value)
        canonical_shifts.add(canonical)
    result["shifts"] = [s for s in shift_ids if s in canonical_shifts]
    if kind == "coverage_change":
        delta = parsed.get("delta")
        if type(delta) is not int or delta == 0:
            raise _Problem("invalid_delta", "delta는 0이 아닌 정수여야 합니다.")
        skill = parsed.get("skill")
        if skill is None or skill == "":
            _missing("skill")
        if not isinstance(skill, str) or skill not in instance["skills"]:
            raise _Problem("invalid_skill", "필요 인원을 변경할 원본 자격을 확인하세요.")
        result["skill"] = skill
        result["delta"] = delta
        return result
    nurse_id = parsed.get("nurse_id")
    if nurse_id is None or nurse_id == "":
        speaker = context.get("speaker")
        if speaker is not None and not isinstance(speaker, dict):
            raise _Problem("invalid_speaker", "speaker는 발화자 정보를 담은 dict여야 합니다.")
        nurse_id = (speaker or {}).get("nurse_id")
    if nurse_id is None or nurse_id == "":
        _missing("nurse_id")
    matches = [n["nurse_id"] for n in instance["nurses"] if nurse_id in (n["nurse_id"], n["name"])]
    if len(matches) != 1:
        raise _Problem("invalid_nurse", "간호사 ID 또는 정확한 합성 이름을 확인하세요.")
    result["nurse_id"] = matches[0]
    strength = parsed.get("strength")
    if strength is None:
        _missing("strength")
    expected = "hard" if kind == "unavailability" else "soft"
    if strength != expected:
        raise _Problem("invalid_strength", "%s의 strength는 %s입니다." % (kind, expected))
    result["strength"] = strength
    return result


def normalize_requests(parsed_requests, context):
    """Return normalized records plus errors/clarifications; does not call an LLM.

    context requires ``instance`` and optionally ``speaker``, ``received_on`` or
    ``as_of``. Never consume partial results when status is not ``ok``.
    """
    if not isinstance(context, dict) or not isinstance(context.get("instance"), dict):
        raise ValueError("context.instance is required")
    issues, clarifications, records = [], [], []
    if not isinstance(parsed_requests, list):
        return {"status": "invalid", "requests": [], "clarifications": [],
                "issues": [{"code": "invalid_requests", "path": "requests", "message": "구조화 요청 리스트가 필요합니다."}]}
    seen = set()
    for i, parsed in enumerate(parsed_requests):
        try:
            record = _one(parsed, context["instance"], context)
            if record["request_id"] in seen:
                raise _Problem("duplicate_request_id", "중복 요청 ID입니다.")
            seen.add(record["request_id"])
            records.append(record)
        except _Problem as problem:
            entry = {"code": problem.code, "path": "requests[%d]" % i, "message": problem.message}
            (clarifications if problem.clarify else issues).append(entry)
    status = "invalid" if issues else "needs_clarification" if clarifications else "ok"
    return {"status": status, "requests": records, "issues": issues, "clarifications": clarifications}


def resolve_requests(requests):
    """Apply canonical requests in receipt order, rejecting invalid references.

    Replacement retires the target and uses the replacing request's ID. A later
    cancellation must reference that new ID, not the retired original ID.
    """
    if not isinstance(requests, list):
        raise ValueError("requests must be a list of canonical request dicts")
    active, seen = {}, set()
    for request in requests:
        if not isinstance(request, dict) or not isinstance(request.get("request_id"), str) or not isinstance(request.get("kind"), str):
            raise ValueError("Each canonical request requires string request_id and kind")
        rid = request["request_id"]
        if rid in seen:
            raise ValueError("Duplicate request ID: " + rid)
        seen.add(rid)
        kind = request["kind"]
        if kind not in ("replace", "cancel", "preference", "unavailability", "coverage_change", "planning_instruction"):
            raise ValueError("Unknown request kind: " + kind)
        if kind in ("replace", "cancel"):
            target = request.get("target_request_id")
            if not isinstance(target, str):
                raise ValueError("target_request_id must be a string")
            if target not in active:
                raise ValueError("Target request is not active: " + target)
            if active[target]["kind"] not in ("preference", "unavailability"):
                raise ValueError("Only individual requests can be replaced/cancelled")
            previous = active.pop(target)
            if kind == "replace":
                if not isinstance(request.get("replacement"), dict) or request["replacement"].get("kind") not in ("preference", "unavailability"):
                    raise ValueError("replacement must be a canonical individual request")
                replacement = deepcopy(request["replacement"])
                if replacement.get("nurse_id") != previous.get("nurse_id"):
                    raise ValueError("Replacement must refer to the same nurse")
                replacement["request_id"] = rid
                active[rid] = replacement
        else:
            active[rid] = deepcopy(request)
    return list(active.values())
