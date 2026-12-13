"""Request interpretation (LLM): natural-language requests -> structured records.

LCEL chain: RunnableParallel(inputs) | ChatPromptTemplate | llm, then a JSON parser.
The records are only proposals; agent/checks.py validates them with normalize_requests.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import date
from operator import itemgetter

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel

from data.instances import days_between

from .checks import base_id
from .llm import is_transient, text_of, usage_of

SYSTEM = """너는 병동 근무 요청 문장을 구조화 레코드로 바꾸는 해석기다. 문장에 없는 내용은 추측하지 않는다.

출력은 JSON 객체 하나만 쓴다.
{{"requests": [레코드, ...], "uncertain": [{{"request_id": "...", "question": "수간호사에게 물을 질문"}}]}}

레코드 규칙
- 요청 하나에 레코드 하나. request_id는 원문의 ID를 그대로 쓴다. 한 요청에 서로 다른 요구가 섞여 있으면 두 번째부터 "<ID>-2", "<ID>-3"을 쓴다.
- kind는 다음 중 하나다.
  - planning_instruction: 수간호사의 편성 지시. policy_refs에 아래 목록의 이름만 쓴다.
    바뀌는 칸 수 상한, 나이트·주말 공정성처럼 목적이나 운영 방식에 대한 지시도 여기에 넣고 policy_refs는 ["source_objective"]로 쓴다. 반영은 모델 구성 단계가 한다.
  - preference: 간호사의 희망("가능하면"). nurse_id, dates, shifts, strength "soft".
  - unavailability: 승인된 병가·휴가·근무 불가. nurse_id, dates, shifts, strength "hard".
  - coverage_change: 수간호사의 필요 인원 변경. dates, shifts, skill, delta(늘리면 양수 정수, 줄이면 음수).
  - replace / cancel: 이전 요청의 변경·취소. target_request_id (replace는 replacement 레코드도).
- dates는 이 달의 일자 정수(예: 3) 또는 YYYY-MM-DD로 쓴다. "오늘", "내일", "모레"는 각 요청의 received_on 기준으로 계산한다. "내일부터 사흘간"은 내일부터 연속 3일이며, "11일부터 13일까지"는 양 끝 날짜를 모두 포함한다. 기간은 날짜 목록으로 풀어 쓴다.
- shifts에는 근무 ID(Early, Day, Late, Night)만 쓴다. 쉬고 싶다·근무에서 빼 달라는 하루 전체 요청은 네 근무를 모두 쓴다.
- nurse_id: 발화자가 간호사이고 본인 이야기이면 발화자 ID를 쓴다. 문장이 이름(예: 간호사5)으로 가리키면 병동 정보의 이름표에서 ID를 찾아 쓴다.
- preference의 shifts는 피하고 싶은 근무다. 특정 근무에 배정해 달라는 희망은 반대로 기록하지 말고, 어떤 근무를 피할지 확인한다.
- 날짜·대상·근무조·자격·변경 대상 등 필수 정보가 모호하면 해당 원문 ID를 uncertain에만 넣는다. 그 요청을 planning_instruction으로 대신하지 않는다. 다른 요청은 계속 처리한다.
- D, E, 주간만으로 근무조를 추측하지 않는다. 하루 전체 휴무는 근무조를 묻지 않는다. 수간호사가 "저"라고 한 개인 요청은 대상 간호사를 묻는다.
- question은 빠진 정보만 묻는 짧은 한국어 질문이다. 예: "어느 날짜에 쉬고 싶으세요?"
- clarifications는 해당 요청에 대한 이전 질문과 수간호사 답변이다. 원문에 답변을 반영하고 정정한 경우 최신 답을 우선한다. 답한 내용을 다시 묻거나 다른 요청에 적용하지 않는다."""

HUMAN = """[병동 정보]
{vocab}

[참고 지식]
{knowledge}

[해석할 요청] (한 줄에 하나, JSON)
{requests}
{feedback}"""


def vocab_text(instance: dict) -> str:
    dates = days_between(instance["start_date"], instance["end_date"])
    wd = "월화수목금토일"
    weekend = [int(d[-2:]) for d in dates if date.fromisoformat(d).weekday() >= 5]
    first = date.fromisoformat(dates[0])
    shifts = ", ".join(f"{s['shift_id']}={s['label']}" for s in instance["shifts"])
    refs = sorted(set(instance["rules"]) | {"coverage", "contracts", "shift_types", "source_objective"})
    return "\n".join([
        f"- 기간: {dates[0]}({wd[first.weekday()]})부터 {dates[-1]}까지 {len(dates)}일. 주말 일자: {weekend}",
        f"- 근무 ID: {shifts}. D, E, 주간은 정확한 근무 ID를 확인한다. N은 Night.",
        f"- 자격(skill): {instance['skills']}",
        "- 간호사 ID(이름): " + ", ".join(f"{n['nurse_id']}({n.get('name', '')})" for n in instance["nurses"]),
        f"- policy_refs에 쓸 수 있는 이름: {refs}",
    ])


def requests_text(raws: list[dict]) -> str:
    keep = ("request_id", "received_on", "speaker", "text", "clarifications")
    return "\n".join(json.dumps({k: r[k] for k in keep if k in r}, ensure_ascii=False) for r in raws)


def feedback_text(feedback: dict[str, list[str]]) -> str:
    if not feedback:
        return ""
    lines = ["", "[이전 해석의 문제] 아래 요청은 지난 해석이 검증을 통과하지 못했다. 문제를 고쳐 다시 해석한다."]
    for rid, msgs in feedback.items():
        lines.append(f"- {rid}: " + " / ".join(msgs))
    return "\n".join(lines)


def make_chain(llm):
    prompt = ChatPromptTemplate.from_messages([("system", SYSTEM), ("human", HUMAN)])
    inputs = RunnableParallel(vocab=itemgetter("vocab"), knowledge=itemgetter("knowledge"),
                              requests=itemgetter("requests"), feedback=itemgetter("feedback"))
    return inputs | prompt | llm


def parse(text: str) -> dict:
    t = re.sub(r"```(?:json)?", "", text)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < i:
        raise ValueError("JSON 객체를 찾지 못했습니다.")
    data = json.loads(t[i:j + 1])
    if not isinstance(data, dict):
        raise ValueError("요청 해석 결과는 JSON 객체여야 합니다.")
    questions = data.get("uncertain") or []
    if isinstance(questions, dict) and "request_id" in questions:
        questions = [questions]
    if not isinstance(questions, list) or any(
        not isinstance(q, dict) or not isinstance(q.get("request_id"), str)
        or not isinstance(q.get("question"), str) or not q["question"].strip() for q in questions
    ):
        raise ValueError('"uncertain"에는 request_id와 question이 필요합니다.')
    data["uncertain"] = questions
    if questions:
        data.setdefault("requests", [])
    if not isinstance(data.get("requests"), list):
        raise ValueError('"requests" 리스트가 없습니다.')
    if any(not isinstance(d, dict) or not isinstance(d.get("request_id"), str) for d in data["requests"]):
        raise ValueError("각 레코드에는 문자열 request_id가 필요합니다.")
    return data


def interpret(llm, raws: list[dict], instance: dict, knowledge: str,
              feedback: dict[str, list[str]]) -> dict:
    """Interpret raws in batches. Returns drafts, uncertain questions, failed IDs and usage."""
    size = max(1, int(os.getenv("AGENT_BATCH", "30")))
    batches = [raws[i:i + size] for i in range(0, len(raws), size)]
    vocab = vocab_text(instance)
    inputs = [{"vocab": vocab, "knowledge": knowledge, "requests": requests_text(b),
               "feedback": feedback_text({r["request_id"]: feedback[r["request_id"]]
                                          for r in b if r["request_id"] in feedback})} for b in batches]
    chain = make_chain(llm)
    cfg = {"max_concurrency": max(1, int(os.getenv("AGENT_CONCURRENCY", "3")))}
    outs = chain.batch(inputs, config=cfg, return_exceptions=True)
    result = {"drafts": [], "uncertain": {}, "failed": {}, "retries": 0, "usage": {"calls": 0, "in": 0, "out": 0}}
    for wait in (6.0, 12.0):           # provider overload: wait, then send the same batches again
        again = [i for i, o in enumerate(outs) if isinstance(o, Exception) and is_transient(o)]
        if not again:
            break
        time.sleep(wait)
        result["retries"] += len(again)
        for i, o in zip(again, chain.batch([inputs[i] for i in again], config=cfg, return_exceptions=True)):
            outs[i] = o
    for batch, out in zip(batches, outs):
        ids = [r["request_id"] for r in batch]
        if isinstance(out, Exception):
            for rid in ids:
                result["failed"][rid] = f"LLM 호출 실패: {type(out).__name__}: {str(out)[:200]}"
            result["error"] = str(out)[:300]
            continue
        u = usage_of(out)
        result["usage"]["calls"] += 1
        result["usage"]["in"] += u["tokens_in"]
        result["usage"]["out"] += u["tokens_out"]
        try:
            data = parse(text_of(out))
        except (ValueError, json.JSONDecodeError) as e:
            for rid in ids:
                result["failed"][rid] = f"출력 JSON 오류: {e}"
            continue
        batch_ids = set(ids)
        for draft in data["requests"]:
            rid = base_id(draft["request_id"], batch_ids)
            if rid and isinstance(draft.get("kind"), str):
                result["drafts"].append(draft)
            elif rid:
                result["failed"][rid] = "레코드에 문자열 kind가 필요합니다."
        for q in data["uncertain"]:
            rid = base_id(q["request_id"], batch_ids)
            if rid:
                prior = result["uncertain"].get(rid, "")
                result["uncertain"][rid] = (prior + " " + q["question"]).strip()
    return result
