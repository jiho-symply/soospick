"""Seeded event construction and date-limited agent observations."""

import hashlib
import json
import random
from copy import deepcopy
from datetime import date, timedelta

from .instances import ROOT, VERSION, SHIFT_LABELS, _registered_path, days_between, load_instance, read_json, work_shifts
from .normalization import normalize_requests, resolve_requests

TEMPLATES = [
    {"template_id": "sick_day", "label": "하루 병가", "duration": 1},
    {"template_id": "sick_multi", "label": "연속 병가", "duration": 3},
    {"template_id": "bereavement", "label": "경조사 휴가", "duration": 3},
    {"template_id": "emergency_leave", "label": "긴급 승인 휴가", "duration": 1},
    {"template_id": "night_unavailable", "label": "나이트 근무 불가", "duration": 1},
    {"template_id": "demand_increase", "label": "필요 인원 증가", "duration": 1},
    {"template_id": "request_change", "label": "기존 요청 변경", "duration": 1},
    {"template_id": "request_cancel", "label": "기존 요청 취소", "duration": 1},
]

COMMON_SCENARIOS = [
    {"scenario_id": "single_sick", "description": "2주차 간호사 1명의 하루 병가", "kind": "events",
     "event_specs": [{"template_id": "sick_day"}]},
    {"scenario_id": "advance_notice", "description": "2주차에 통보한 하루 뒤부터 3일간 경조사 휴가", "kind": "events",
     "event_specs": [{"template_id": "bereavement", "effective_offset": 1, "duration": 3}]},
    {"scenario_id": "compound_disruption", "description": "같은 날 긴급 휴가 1명과 Night/Nurse 필요 인원 1명 증가", "kind": "events",
     "event_specs": [{"template_id": "emergency_leave"},
                     {"template_id": "demand_increase", "shift": "Night", "skill": "Nurse", "delta": 1}]},
    {"scenario_id": "infeasible_shortage", "description": "필수 수요가 있는 날 HeadNurse 자격자 전원 근무 불가",
     "kind": "qualified_shortage", "skill": "HeadNurse"},
]


def load_scenario(scenario_id):
    """Load a common definition, not bound to an instance or specific nurse."""
    return read_json(_registered_path("scenarios", scenario_id))


def load_expectations(scenario):
    """Derive evaluation-only interpretations from a generated scenario dict.

    A common definition alone has no instance, target or date. Generate a case
    first. Event text/timing must still match its resolved generation settings.
    """
    if not isinstance(scenario, dict) or 'instance_id' not in scenario:
        raise ValueError("Pass the generated scenario dict: load_expectations(generate_scenario(instance_id, scenario_id, seed))")
    instance = load_instance(scenario["instance_id"])
    initial = read_json(ROOT / "evaluation" / (instance["instance_id"] + ".json"))["initial_requests"]
    rebuilt, oracle = _compile_scenario(instance, scenario["generation_specs"], scenario["seed"], initial)
    if rebuilt["events"] != scenario["events"]:
        raise ValueError("Event text/timing differs from generation settings; annotate edited cases separately")
    oracle["scenario_id"] = scenario["scenario_id"]
    return oracle


def _materialize_common(instance, definition, seed):
    """Resolve one shared event date and instance-local targets for a preset."""
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    rng = random.Random(seed)
    if definition["kind"] == "qualified_shortage":
        skill = definition["skill"]
        dates = sorted({r["date"] for r in instance["coverage"]
                        if 8 <= int(r["date"][-2:]) <= 14 and r["skill"] == skill and r["minimum"] > 0})
        qualified = [n["nurse_id"] for n in instance["nurses"] if skill in n["skills"]]
        if not dates or not qualified:
            raise ValueError("The instance lacks the skill/demand required by this common scenario")
        on = int(rng.choice(dates)[-2:])
        return [{"template_id": "sick_day", "on_day": on, "nurse_id": n} for n in qualified]
    on = rng.randint(8, 14)
    specs = deepcopy(definition["event_specs"])
    for spec in specs:
        spec["on_day"] = on
        offset = spec.pop("effective_offset", 0)
        if offset:
            spec["effective_day"] = on + offset
        if spec["template_id"] != "demand_increase":
            spec["nurse_id"] = rng.choice(instance["nurses"])["nurse_id"]
    return specs


def _shortage_proof(instance, initial, events, expectations):
    """Recognize a sufficient impossibility condition, without solving."""
    stream = deepcopy(initial)
    for event in events:
        expected = expectations[event["event_id"]]
        if expected["status"] == "ok":
            stream.extend(expected["requests"])
    active = resolve_requests(stream)
    all_shifts = set(work_shifts(instance))
    for day in sorted({d for r in active if r["kind"] == "unavailability" for d in r["dates"]}):
        absent = {r["nurse_id"] for r in active if r["kind"] == "unavailability"
                  and day in r["dates"] and set(r["shifts"]) == all_shifts}
        for skill in instance["skills"]:
            qualified = [n["nurse_id"] for n in instance["nurses"] if skill in n["skills"]]
            required = sum(r["minimum"] for r in instance["coverage"] if r["date"] == day and r["skill"] == skill)
            if qualified and set(qualified) <= absent and required > 0:
                return {"date": day, "skill": skill, "qualified_nurses": qualified,
                        "available_qualified_nurses": 0, "minimum_required": required,
                        "reason": "Every qualified nurse unavailable; source minimum is positive"}
    return None


def _integer(value, label, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError("%s must be an integer >= %d" % (label, minimum))
    return value


def _compile_scenario(instance, event_specs, seed, initial_expectations):
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    if not isinstance(event_specs, list):
        raise ValueError("event_specs must be a list")
    templates = {t["template_id"]: t for t in TEMPLATES}
    rng = random.Random(seed)
    first, last = date.fromisoformat(instance["start_date"]), date.fromisoformat(instance["end_date"])
    nurses = {n["nurse_id"]: n for n in instance["nurses"]}
    known = {r["request_id"]: r for r in initial_expectations}
    events, expected, resolved_specs = [], {}, []
    for i, raw in enumerate(event_specs):
        if not isinstance(raw, dict) or not isinstance(raw.get("template_id"), str) or raw["template_id"] not in templates:
            raise ValueError("Unknown event template: %r" % raw)
        spec = deepcopy(raw)
        template_id = spec["template_id"]
        allowed = {"template_id", "on_day", "effective_day", "duration", "nurse_id"}
        if template_id == "demand_increase":
            allowed |= {"shift", "skill", "delta"}
        if template_id in ("request_change", "request_cancel"):
            allowed |= {"target_request_id"}
        if set(spec) - allowed:
            raise ValueError("Unsupported event options: %s" % sorted(set(spec) - allowed))
        on = _integer(spec["on_day"] if "on_day" in spec else rng.randint(8, 14), "on_day")
        effective = _integer(spec.get("effective_day", on), "effective_day")
        duration = _integer(spec.get("duration", templates[template_id]["duration"]), "duration")
        if on > last.day or effective < on or effective + duration - 1 > last.day:
            raise ValueError("Event must be announced in-month and affect current/future in-month dates")
        if template_id in ("sick_day", "request_change", "request_cancel") and duration != 1:
            raise ValueError("This template requires duration=1")
        if template_id == "request_cancel" and "effective_day" in spec:
            raise ValueError("Cancellation takes effect on receipt; do not supply effective_day")
        announced = first.replace(day=on).isoformat()
        dates = [(first.replace(day=effective) + timedelta(days=d)).isoformat() for d in range(duration)]
        rid = "E%03d" % (i + 1)
        shifts = ["Night"] if template_id == "night_unavailable" else work_shifts(instance)
        default_target = next((r["request_id"] for r in initial_expectations
                               if r["kind"] == "preference" and all(d >= announced for d in r["dates"])), None)
        target = spec.get("target_request_id", default_target)
        if template_id in ("request_change", "request_cancel"):
            if not isinstance(target, str) or target not in known:
                raise ValueError("Unknown or not-yet-generated target request")
            old = known[target]
            if old["kind"] not in ("preference", "unavailability"):
                raise ValueError("Target must be an individual request")
            if any(d < announced for d in old["dates"]):
                raise ValueError("Cannot replace/cancel requests covering already elapsed dates")
            nurse = old["nurse_id"]
            if "nurse_id" in spec and spec["nurse_id"] != nurse:
                raise ValueError("Target request belongs to a different nurse")
        elif template_id == "demand_increase":
            if "nurse_id" in spec:
                raise ValueError("Coverage change has no individual nurse")
            nurse = None
        else:
            nurse = spec["nurse_id"] if "nurse_id" in spec else rng.choice(list(nurses))
            if not isinstance(nurse, str) or nurse not in nurses:
                raise ValueError("Unknown nurse ID")
        speaker = {"role": "nurse", "nurse_id": nurse} if nurse else {"role": "head_nurse"}
        interval = "%d일" % effective if duration == 1 else "%d~%d일" % (effective, effective + duration - 1)
        parsed = {"request_id": rid, "kind": "unavailability", "nurse_id": nurse,
                  "dates": dates, "shifts": shifts, "strength": "hard"}
        if template_id == "sick_day":
            text = ("오늘 몸이 아파 병가가 승인됐어요. 오늘은 모든 근무가 불가능합니다."
                    if on == effective else "%s 병가가 승인됐어요. 그날은 모든 근무가 불가능합니다." % interval)
        elif template_id == "sick_multi":
            text = "%s 병가가 승인됐습니다. 이 기간에는 어떤 근무도 할 수 없습니다." % interval
        elif template_id == "bereavement":
            text = "%s 경조사 휴가가 승인됐습니다. 해당 기간 모든 근무가 불가능합니다." % interval
        elif template_id == "emergency_leave":
            text = "긴급한 가족 사정으로 %s 휴가가 승인됐어요. 모든 근무에서 제외해주세요." % interval
        elif template_id == "night_unavailable":
            text = "%s 나이트는 근무할 수 없어요. 데이나 이브닝은 가능합니다." % interval
        elif template_id == "demand_increase":
            shift = spec.get("shift", "Night")
            if not isinstance(shift, str) or shift not in work_shifts(instance):
                raise ValueError("shift must be a source shift ID")
            skill = spec.get("skill", "Nurse")
            if not isinstance(skill, str) or skill not in instance["skills"]:
                raise ValueError("skill must be a source skill ID")
            delta = _integer(spec.get("delta", 1), "delta")
            label = SHIFT_LABELS.get(shift, shift)
            text = "%s %s(%s) 근무에서 %s 자격을 담당할 최소 인원과 목표 인원을 기존보다 각각 %d명 늘려주세요. 다른 자격의 필요 인원은 유지합니다." % (interval, label, shift, skill, delta)
            parsed = {"request_id": rid, "kind": "coverage_change", "dates": dates,
                      "shifts": [shift], "skill": skill, "delta": delta}
            spec.update(shift=shift, skill=skill, delta=delta)
        elif template_id == "request_change":
            labels = {s: SHIFT_LABELS.get(s, s) for s in work_shifts(instance)}
            shifts_text = "/".join(labels[s] for s in old["shifts"])
            if old["kind"] == "preference":
                text = "이전 요청 %s를 변경할게요. 새 요청은 %s %s를 가능하면 피하고 싶다는 것입니다. 이전 요청은 대체해주세요." % (target, interval, shifts_text)
            else:
                text = "승인된 요청 %s의 변경이 승인됐어요. 이제 %s %s 근무가 불가능합니다. 이전 요청은 대체해주세요." % (target, interval, shifts_text)
            replacement = {"request_id": rid, "kind": old["kind"], "nurse_id": nurse,
                           "dates": dates, "shifts": old["shifts"], "strength": old["strength"]}
            parsed = {"request_id": rid, "kind": "replace", "target_request_id": target, "replacement": replacement}
        else:
            text = "이전 요청 %s는 취소할게요. 그 요청에 따른 조건을 해제해주세요." % target
            parsed = {"request_id": rid, "kind": "cancel", "target_request_id": target}
        message = {"request_id": rid, "received_on": announced, "speaker": speaker, "text": text}
        events.append({"event_id": rid, "announced_on": announced, "origin": "project_extension", "message": message})
        normalized = normalize_requests([parsed], {"instance": instance, "received_on": announced})
        expected[rid] = {"parsed_requests": [parsed], **normalized, "feasibility": "not_certified"}
        if normalized["status"] == "ok":
            known[rid] = parsed["replacement"] if parsed["kind"] == "replace" else parsed
        spec.update(on_day=on)
        if template_id != "request_cancel":
            spec.update(effective_day=effective, duration=duration)
        if nurse:
            spec["nurse_id"] = nurse
        resolved_specs.append(spec)
    events.sort(key=lambda e: (e["announced_on"], e["event_id"]))
    chronological = list(initial_expectations)
    for event in events:
        oracle = expected[event["event_id"]]
        if oracle["status"] == "ok":
            chronological.extend(oracle["requests"])
        elif oracle["status"] != "needs_clarification":
            raise ValueError("Invalid generated event interpretation: %r" % oracle)
    resolve_requests(chronological)
    identity = json.dumps({"instance_id": instance["instance_id"], "seed": seed, "specs": resolved_specs},
                          ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    identifier = "generated_" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
    scenario = {"schema_version": VERSION, "scenario_id": identifier, "instance_id": instance["instance_id"],
                "event_origin": "project_extension_not_observed_incident_data",
                "seed": seed, "generation_specs": resolved_specs, "events": events}
    evaluation = {"schema_version": VERSION, "scenario_id": identifier, "instance_id": instance["instance_id"],
                  "initial_requests": deepcopy(initial_expectations), "events": expected,
                  "feasibility": "not_certified"}
    proof = _shortage_proof(instance, initial_expectations, events, expected)
    if proof:
        evaluation.update(feasibility="proven_infeasible", proof=proof)
    return scenario, evaluation


def generate_scenario(instance_id, event_specs, seed):
    """Combine instance x common scenario ID (or custom event list) x seed."""
    instance = load_instance(instance_id)
    initial = read_json(ROOT / "evaluation" / (instance_id + ".json"))["initial_requests"]
    common_id = event_specs if isinstance(event_specs, str) else None
    if common_id is not None:
        event_specs = _materialize_common(instance, load_scenario(common_id), seed)
    scenario = _compile_scenario(instance, event_specs, seed, initial)[0]
    if common_id is not None:
        scenario["common_scenario_id"] = common_id
    return scenario


def get_observation(scenario, as_of, current_roster=None):
    """Return a fresh, whitelisted agent input without future events or gold.

    This function is stateless. Callers own the accepted roster and must pass
    its latest version on each subsequent date. All disclosed raw requests are
    included on each call, making skipped quiet dates safe.
    """
    instance = load_instance(scenario["instance_id"])
    try:
        canonical = date.fromisoformat(as_of).isoformat()
    except (ValueError, TypeError):
        raise ValueError("as_of must be an ISO date")
    if canonical != as_of or not instance["start_date"] <= as_of <= instance["end_date"]:
        raise ValueError("as_of must be a date in this month")
    if current_roster is None and as_of != instance["start_date"]:
        raise ValueError("current_roster from your agent/solver is required after initial planning")
    current = []
    if current_roster is not None:
        from .validation import roster_index
        _, problems = roster_index(current_roster, instance)
        if problems:
            raise ValueError("Invalid current roster structure: %r" % problems[:3])
        current = [{key: row.get(key) for key in ("nurse_id", "date", "shift", "skill")} for row in current_roster]
    visible = sorted((e for e in scenario["events"] if e["announced_on"] <= as_of),
                     key=lambda e: (e["announced_on"], e["event_id"]))
    def public_message(message):
        return {key: deepcopy(message[key]) for key in ("request_id", "received_on", "speaker", "text")}
    requests = [public_message(r) for r in instance["initial_requests"]]
    # Source request annotations contain parsed weekday/shift labels; keep them
    # in the auditable resource, but exclude them from the agent-facing copy.
    instance["initial_requests"] = deepcopy(requests)
    requests.extend(public_message(e["message"]) for e in visible)
    return {"schema_version": VERSION, "instance": instance, "as_of": as_of,
            "requests": requests,
            "new_events": [{"event_id": e["event_id"], "announced_on": e["announced_on"],
                            "message": public_message(e["message"])} for e in visible if e["announced_on"] == as_of],
            "current_roster": deepcopy(current),
            "fixed_assignments": [deepcopy(r) for r in current if r["date"] < as_of],
            "modifiable_dates": days_between(as_of, instance["end_date"])}
