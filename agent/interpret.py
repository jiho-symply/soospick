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
- 근무조나 대상을 정말 정할 수 없을 때만 그 요청을 uncertain에 넣고, 레코드에는 추측한 값을 넣지 않는다."""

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
        f"- 근무 ID: {shifts}. 국내 3교대 표기 D는 Early와 Day 중 하나라 근무 ID로 정할 수 없다. E는 Late, N은 Night.",
        f"- 자격(skill): {instance['skills']}",
        "- 간호사 ID(이름): " + ", ".join(f"{n['nurse_id']}({n.get('name', '')})" for n in instance["nurses"]),
        f"- policy_refs에 쓸 수 있는 이름: {refs}",
    ])


def requests_text(raws: list[dict]) -> str:
    keep = ("request_id", "received_on", "speaker", "text")
    return "\n".join(json.dumps({k: r[k] for k in keep}, ensure_ascii=False) for r in raws)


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
    if not isinstance(data, dict) or not isinstance(data.get("requests"), list):
        raise ValueError('"requests" 리스트가 없습니다.')
    return data


def interpret(llm, raws: list[dict], instance: dict, knowledge: str,
              feedback: dict[str, list[str]]) -> dict:
    """Interpret raws in batches. Returns drafts, uncertain questions, failed IDs and usage."""
    size = int(os.getenv("AGENT_BATCH", "30"))
    batches = [raws[i:i + size] for i in range(0, len(raws), size)]
    vocab = vocab_text(instance)
    inputs = [{"vocab": vocab, "knowledge": knowledge, "requests": requests_text(b),
               "feedback": feedback_text({r["request_id"]: feedback[r["request_id"]]
                                          for r in b if r["request_id"] in feedback})} for b in batches]
    chain = make_chain(llm)
    cfg = {"max_concurrency": int(os.getenv("AGENT_CONCURRENCY", "3"))}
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
        result["drafts"] += [d for d in data["requests"] if isinstance(d, dict)]
        for q in data.get("uncertain") or []:
            if isinstance(q, dict) and q.get("request_id"):
                result["uncertain"][str(q["request_id"])] = str(q.get("question") or "확인이 필요합니다.")
    return result
