"""Model composition (LLM): choose the model spec and call the solve_roster tool.

The LLM sees the situation, the checked requests, the head nurse's instruction text, the
component list and the default spec. It answers with one solve_roster tool call; nothing
is solved until agent/spec.py has checked the arguments.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from operator import itemgetter

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel

from .llm import text_of, usage_of, with_retry
from .spec import ModelSpec, registry_table, tool_schema

SYSTEM = """너는 수간호사의 근무표 편성 판단을 대신해 수리모델을 구성하는 담당이다.
상황과 검증된 요청, 운영 지시를 보고 solve_roster 도구를 한 번 호출한다.

규칙
- 구성 요소 목록 안에서만 고른다. 제약식을 새로 만들지 않는다.
- 필수 요소: H1~H4는 항상 넣는다. 근무 불가 요청이 있으면 UNAVAILABILITY, 수요 변경 요청이 있으면 COVERAGE_CHANGE, 재편성이면 FREEZE_PAST를 넣는다.
- 가중치는 기본 사양의 값을 쓴다. 운영 지시가 분명히 바꾸라고 한 것만 바꾸고, 그 근거 구절을 quotes에 원문 그대로 적는다.
- 선택 요소(change_cap, fairness)는 운영 지시에 근거 구절이 있을 때만 넣고, quote에 원문 그대로 적는다. 쓰지 않는 선택 요소는 아예 넣지 않는다 ("N/A"나 0으로 채우지 않는다).
- quote는 운영 지시 한 줄 안의 구절이다. 근거가 여러 지시에 나뉘면(예: 나이트와 주말 공정성을 각각 요청해 fairness target=both) 구절마다 줄을 바꿔 적는다.
- 운영 지시가 원본 조건 유지뿐이면 기본 사양을 그대로 쓴다.
- evidence에는 참고한 지식 ID를, reason에는 한 문장 이유를 쓴다.
- 도구 호출 외의 말은 하지 않는다. 도구 호출을 할 수 없으면 {{"name": "solve_roster", "args": {{...}}}} JSON 하나만 쓴다."""

HUMAN = """[상황] {situation}

[검증된 요청 요약]
{summary}

[운영 지시 원문]
{instructions}

[구성 요소 목록]
{registry}

[기본 사양]
{default_spec}

[참고 지식]
{knowledge}
{feedback}"""


def summarize(active: list[dict], dropped: list[str]) -> str:
    kinds = Counter(r["kind"] for r in active)
    lines = [f"- 종류별 건수: {dict(kinds)}"]
    for r in active:
        if r["kind"] == "unavailability":
            lines.append(f"- 근무 불가 {r['request_id']}: {r['nurse_id']} {r['dates']} {r['shifts']}")
        elif r["kind"] == "coverage_change":
            lines.append(f"- 수요 변경 {r['request_id']}: {r['dates']} {r['shifts']} {r['skill']} {r['delta']:+d}")
    if dropped:
        lines.append(f"- 해석하지 못해 모델에서 뺀 희망 요청: {dropped}")
    return "\n".join(lines)


def make_chain(llm, default_solver: str):
    prompt = ChatPromptTemplate.from_messages([("system", SYSTEM), ("human", HUMAN)])
    inputs = RunnableParallel(**{k: itemgetter(k) for k in
                                 ("situation", "summary", "instructions", "registry", "default_spec",
                                  "knowledge", "feedback")})
    try:
        bound = llm.bind_tools([tool_schema(default_solver)])
    except (NotImplementedError, AttributeError):
        bound = llm
    return inputs | prompt | bound


def tool_call_of(msg) -> dict | None:
    """The solve_roster call from a message: a real tool call, or JSON text as a fallback."""
    calls = getattr(msg, "tool_calls", None) or []
    if len(calls) > 1 or getattr(msg, "invalid_tool_calls", None):
        return None
    if calls:
        return {"name": calls[0].get("name"), "args": calls[0].get("args") or {}}
    text = re.sub(r"```(?:json)?", "", text_of(msg))
    i, j = text.find("{"), text.rfind("}")
    if i < 0 or j < i:
        return None
    try:
        data = json.loads(text[i:j + 1])
    except json.JSONDecodeError:
        return None
    if isinstance(data, dict) and "args" in data:
        return {"name": data.get("name"), "args": data["args"]}
    if isinstance(data, dict) and "spec" in data:
        return {"name": "solve_roster", "args": data}
    return None


def compose(llm, *, problem: str, active: list[dict], dropped: list[str], instructions: list[str],
            default: ModelSpec, default_solver: str, knowledge: str, feedback: list[str]) -> dict:
    situation = ("정규편성: 월초 28일 근무표를 새로 만든다." if problem == "rostering" else
                 "재편성: 사건 공개일 전날까지는 고정하고, 남은 날짜를 기존 표에서 적게 바꿔 다시 짠다.")
    fb = ""
    if feedback:
        fb = "\n[지난 도구 호출의 문제] 아래를 고쳐 다시 호출한다.\n" + "\n".join(f"- {m}" for m in feedback)
    payload = {
        "situation": situation,
        "summary": summarize(active, dropped),
        "instructions": "\n".join(f"- {t}" for t in instructions) or "- (없음)",
        "registry": registry_table(),
        "default_spec": json.dumps({"spec": default.model_dump(exclude_defaults=False), "solver": default_solver},
                                   ensure_ascii=False),
        "knowledge": knowledge,
        "feedback": fb,
    }
    chain = make_chain(llm, default_solver)
    msg, retries = with_retry(lambda: chain.invoke(payload))
    u = usage_of(msg)
    return {"call": tool_call_of(msg), "retries": retries,
            "usage": {"calls": 1 + retries, "in": u["tokens_in"], "out": u["tokens_out"]}}
