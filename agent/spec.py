"""Model specification: the component registry, the default spec and spec validation.

The LLM fills in a ``ModelSpec`` (through the ``solve_roster`` tool call). Code checks it
against the registry before anything is solved: the LLM may choose values, never new
constraints.
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# hard components. Every key here is built by agent/inrc2_model.py.
HARD = {
    "H1": "하루 한 근무",
    "H2": "근무·자격별 최소 인원",
    "H3": "금지 근무 전환",
    "H4": "자격 보유자만 배정",
    "UNAVAILABILITY": "근무 불가 요청",
    "COVERAGE_CHANGE": "수요 변경 요청",
    "FREEZE_PAST": "지난 날짜 고정",
}
ALWAYS_HARD = ("H1", "H2", "H3", "H4")

# soft components: objective weight keys. The first eight are the source S1-S7 weights.
SOURCE_WEIGHTS = ("optimal_coverage", "consecutive_same_shift", "consecutive_work", "consecutive_off",
                  "preferences", "complete_weekends", "total_assignments", "working_weekends")
OBJECTIVE_KEYS = SOURCE_WEIGHTS + ("changes",)
CHANGE_WEIGHT = 5          # same per-cell weight as the benchmark Oracle
WEIGHT_RANGE = (0, 1000)

SOLVERS = ("gurobi", "cplex", "cpsat")


class ChangeCap(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: int = Field(ge=0, description="최대로 바꿀 수 있는 칸 수")
    quote: str = Field(description="근거가 된 운영 지시 구절 (원문 그대로)")


class Fairness(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: Literal["night", "weekend", "both"]
    weight: int = Field(ge=1, le=WEIGHT_RANGE[1])
    quote: str = Field(description="근거가 된 운영 지시 구절 (원문 그대로)")


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid")
    change_cap: Optional[ChangeCap] = None
    fairness: Optional[Fairness] = None


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(description="기본값과 다르게 정한 목적 요소 키")
    quote: str = Field(description="근거가 된 운영 지시 구절 (원문 그대로)")


class ModelSpec(BaseModel):
    """Arguments of the solve_roster tool: which components to build and with what values."""
    model_config = ConfigDict(extra="forbid")
    problem: Literal["rostering", "rerostering"]
    hard: list[str] = Field(description="필수 구성 요소 키 목록")
    objective: dict[str, int] = Field(description="목적 구성 요소 키 -> 가중치")
    options: Options = Field(default_factory=Options)
    quotes: list[Quote] = Field(default_factory=list, description="기본값과 다른 가중치의 근거 구절")
    evidence: list[str] = Field(default_factory=list, description="참고한 지식 ID")
    reason: str = ""


PLACEHOLDERS = {"", "n/a", "na", "none", "null", "-", "없음", "해당없음", "해당 없음"}


def tidy(raw: dict) -> dict:
    """Read the tool arguments the way they were meant before strict validation.

    Function-calling models often fill every field of a nested schema. An option whose
    quote is a placeholder ("N/A", "") or whose weight is 0 is read as not set; a quote
    list entry without a key is dropped. A real option still needs a real quote.
    """
    spec = {k: v for k, v in (raw or {}).items() if v is not None}
    if isinstance(spec.get("quotes"), list):
        spec["quotes"] = [q for q in spec["quotes"] if isinstance(q, dict)
                          and str(q.get("quote", "")).strip().lower() not in PLACEHOLDERS]
    opts = spec.get("options")
    if isinstance(opts, dict):
        keep = {}
        for name, opt in opts.items():
            if not isinstance(opt, dict) or str(opt.get("quote", "")).strip().lower() in PLACEHOLDERS:
                continue
            if name == "fairness" and not opt.get("weight"):
                continue
            keep[name] = opt
        spec["options"] = keep
    return spec


def required_hard(problem: str, active: list[dict]) -> list[str]:
    keys = list(ALWAYS_HARD)
    if any(r["kind"] == "unavailability" for r in active):
        keys.append("UNAVAILABILITY")
    if any(r["kind"] == "coverage_change" for r in active):
        keys.append("COVERAGE_CHANGE")
    if problem == "rerostering":
        keys.append("FREEZE_PAST")
    return keys


def default_weights(instance: dict, problem: str) -> dict[str, int]:
    src = instance["source_objective"]["weights"]
    weights = {k: int(src[k]) for k in SOURCE_WEIGHTS}
    if problem == "rerostering":
        weights["changes"] = CHANGE_WEIGHT
    return weights


def default_spec(instance: dict, problem: str, active: list[dict]) -> ModelSpec:
    return ModelSpec(problem=problem, hard=required_hard(problem, active),
                     objective=default_weights(instance, problem),
                     reason="운영 지시가 원본 조건 유지뿐이라 기본 사양 사용")


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


QUOTE_HINT = "구절은 운영 지시 한 줄 안에서 그대로 옮기고, 여러 지시를 근거로 삼으면 구절마다 줄을 바꿔 적습니다"


def quote_parts(quote: str) -> list[str]:
    """One quote may cite several instructions, one phrase per line ('- ' bullets allowed)."""
    return [p for p in (re.sub(r"^\s*(?:[-*•·]|\d+[.)])\s*", "", line) for line in (quote or "").splitlines())
            if _squash(p)]


def quote_found(quote: str, instructions: list[str]) -> bool:
    """Every phrase of the quote appears verbatim (spaces ignored) inside one of the instructions."""
    parts = [_squash(p) for p in quote_parts(quote)]
    return bool(parts) and all(len(q) >= 2 and any(q in _squash(t) for t in instructions) for q in parts)


def check_spec(spec: ModelSpec, *, problem: str, instance: dict, active: list[dict],
               instructions: list[str]) -> list[str]:
    """Return a list of problems (empty when the spec may be solved)."""
    errors = []
    if spec.problem != problem:
        errors.append(f"problem은 '{problem}'이어야 합니다 (받은 값: '{spec.problem}').")
    unknown_hard = [k for k in spec.hard if k not in HARD]
    if unknown_hard:
        errors.append(f"목록에 없는 필수 요소: {unknown_hard}. 사용 가능: {list(HARD)}")
    missing = [k for k in required_hard(problem, active) if k not in spec.hard]
    if missing:
        errors.append(f"빠진 필수 요소: {missing}")
    if problem == "rostering" and "FREEZE_PAST" in spec.hard:
        errors.append("정규편성에는 FREEZE_PAST를 넣지 않습니다.")
    unknown_obj = [k for k in spec.objective if k not in OBJECTIVE_KEYS]
    if unknown_obj:
        errors.append(f"목록에 없는 목적 요소: {unknown_obj}. 사용 가능: {list(OBJECTIVE_KEYS)}")
    if problem == "rostering" and spec.objective.get("changes"):
        errors.append("정규편성에는 changes 가중치를 넣지 않습니다 (비교할 기존 표가 없음).")
    lo, hi = WEIGHT_RANGE
    bad = {k: v for k, v in spec.objective.items() if not lo <= v <= hi}
    if bad:
        errors.append(f"가중치는 {lo}~{hi} 사이 정수여야 합니다: {bad}")
    defaults = default_weights(instance, problem)
    quotes = {q.key: q.quote for q in spec.quotes}
    for key, value in defaults.items():
        given = spec.objective.get(key)
        if given is None:
            errors.append(f"목적 요소 '{key}'가 빠졌습니다 (기본값 {value}).")
        elif given != value and not quote_found(quotes.get(key, ""), instructions):
            errors.append(f"'{key}' 가중치를 기본값 {value}에서 {given}(으)로 바꾸려면 "
                          f"quotes에 {{key: '{key}', quote: 운영 지시 원문 구절}}이 있어야 합니다.")
    opts = spec.options
    if opts.change_cap is not None:
        if problem != "rerostering":
            errors.append("change_cap은 재편성에서만 씁니다.")
        if not quote_found(opts.change_cap.quote, instructions):
            errors.append(f"change_cap의 근거 구절이 운영 지시 원문에 없습니다: {opts.change_cap.quote!r}. {QUOTE_HINT}")
    if opts.fairness is not None and not quote_found(opts.fairness.quote, instructions):
        errors.append(f"fairness의 근거 구절이 운영 지시 원문에 없습니다: {opts.fairness.quote!r}. {QUOTE_HINT}")
    return errors


def registry_table() -> str:
    """Component list shown to the LLM in the compose_model prompt."""
    lines = ["필수 요소 (hard):"]
    lines += [f"- {k}: {v}" for k, v in HARD.items()]
    lines.append("목적 요소 (objective 가중치 키):")
    names = {"optimal_coverage": "목표 인원 부족 (S1)", "consecutive_same_shift": "같은 근무 연속 (S2)",
             "consecutive_work": "연속 근무 (S2)", "consecutive_off": "연속 휴무 (S3)",
             "preferences": "희망 휴무·근무 (S4)", "complete_weekends": "주말 이틀 함께 (S5)",
             "total_assignments": "총 배정 횟수 (S6)", "working_weekends": "근무 주말 수 (S7)",
             "changes": "바뀐 칸 수 (재편성만)"}
    lines += [f"- {k}: {names[k]}" for k in OBJECTIVE_KEYS]
    lines.append("선택 요소 (options, 운영 지시에 근거 구절이 있을 때만):")
    lines.append("- change_cap: {value, quote} 바뀐 칸 수 상한 (재편성만)")
    lines.append("- fairness: {target: night|weekend|both, weight, quote} 야간·주말 근무 편중 완화")
    return "\n".join(lines)


def tool_schema(default_solver: str) -> dict:
    """solve_roster tool definition for bind_tools (plain JSON schema, no additionalProperties)."""
    text = {"type": "string"}
    quote_obj = lambda props: {"type": "object", "properties": props}  # noqa: E731
    spec = {
        "type": "object",
        "properties": {
            "problem": {"type": "string", "enum": ["rostering", "rerostering"]},
            "hard": {"type": "array", "items": {"type": "string", "enum": list(HARD)}},
            "objective": {**quote_obj({k: {"type": "integer"} for k in OBJECTIVE_KEYS}),
                          "description": "목적 요소별 가중치. changes는 재편성에서만 넣는다."},
            "options": {"description": "운영 지시에 근거 구절이 있을 때만 넣는다. 없으면 이 필드를 생략한다.", **quote_obj({
                "change_cap": quote_obj({"value": {"type": "integer"}, "quote": text}),
                "fairness": quote_obj({"target": {"type": "string", "enum": ["night", "weekend", "both"]},
                                       "weight": {"type": "integer"}, "quote": text}),
            })},
            "quotes": {"type": "array",
                       "description": "기본값과 다르게 정한 가중치마다 {key, quote}. 바꾼 가중치가 없으면 빈 목록.",
                       "items": {"type": "object", "properties": {"key": text, "quote": text},
                                 "required": ["key", "quote"]}},
            "evidence": {"type": "array", "items": text},
            "reason": text,
        },
        "required": ["problem", "hard", "objective"],
    }
    return {
        "name": "solve_roster",
        "description": ("구성한 모델 사양으로 근무표를 풉니다. 사양은 구성 요소 목록 안에서만 고릅니다. "
                        f"solver는 운영 지시에 지정이 없으면 '{default_solver}'를 씁니다."),
        "parameters": {"type": "object",
                       "properties": {"spec": spec, "solver": {"type": "string", "enum": list(SOLVERS)}},
                       "required": ["spec", "solver"]},
    }
