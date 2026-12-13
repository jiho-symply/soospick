"""Result explanation: a code template (benchmark) or an LLM summary with cited evidence (demo)."""
from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

from .llm import text_of, usage_of

STATUS_KO = {"optimal": "최적해", "feasible": "시간 안에 찾은 해", "infeasible": "해 없음",
             "timeout": "시간 초과", "error": "오류"}


def template(state: dict) -> str:
    status = state.get("status", "error")
    lines = [f"[{STATUS_KO.get(status, status)}] {'재편성' if state.get('problem') == 'rerostering' else '신규 편성'}"]
    rv = state.get("review") or {}
    if rv.get("valid"):
        lines.append(f"- 필수 조건 위반 0, soft 비용 {rv.get('soft_total')}")
        if rv.get("changes_from_base") is not None:
            lines.append(f"- 기존 표에서 바뀐 칸 {rv['changes_from_base']}")
        if rv.get("soft_terms"):
            lines.append("- 비용 구성: " + ", ".join(f"{k} {v}" for k, v in rv["soft_terms"].items()))
    if state.get("diagnosis"):
        lines.append("- 원인 진단:\n" + state["diagnosis"])
    sol = state.get("solver_info") or {}
    if sol:
        lines.append(f"- 솔버 {sol.get('solver')} {sol.get('status')} {sol.get('seconds', 0):.1f}초")
    if state.get("dropped"):
        lines.append(f"- 해석하지 못해 모델에서 뺀 희망 요청: {', '.join(state['dropped'])}")
    spec = state.get("spec")
    if spec and spec.get("evidence"):
        lines.append(f"- 참고 지식: {', '.join(spec['evidence'])}")
    return "\n".join(lines)


SYSTEM = """너는 수간호사에게 근무표 결과를 보고하는 담당이다. 아래 검증 결과만 근거로 짧게 설명한다.
- "- "로 시작하는 줄 3~6개만 쓴다. 인사말은 쓰지 않는다.
- 각 줄 끝에 근거를 [ID] 형식으로 붙인다. 쓸 수 있는 ID: {ids}
- 검증 결과에 없는 내용은 쓰지 않는다."""


def explain_llm(llm, state: dict) -> dict:
    facts = template(state)
    ids = list(dict.fromkeys(["검증", "진단"] + (state.get("knowledge_ids") or [])
                             + [r["request_id"] for r in state.get("new_records") or []]))
    prompt = ChatPromptTemplate.from_messages([("system", SYSTEM), ("human", "[검증 결과]\n{facts}")])
    msg = (prompt | llm).invoke({"facts": facts, "ids": ", ".join(ids)})
    text = text_of(msg).strip()
    lines = [ln for ln in text.splitlines() if ln.startswith("- ")]
    cited = [ln for ln in lines if any(f"[{i}]" in ln for i in ids)]
    u = usage_of(msg)
    return {"text": "\n".join(lines) or facts, "cited_ratio": round(len(cited) / len(lines), 2) if lines else 0.0,
            "usage": {"calls": 1, "in": u["tokens_in"], "out": u["tokens_out"]}}
