"""LangGraph pipeline of agent/PIPELINE.md and the benchmark entry point ``run_agent``.

LLM steps: interpret, compose_model, explain (demo). Everything else is code. One router
reads the code each node leaves in the state; no branch depends on LLM wording.

Print the diagram used in PIPELINE.md:  python -m agent.pipeline
"""
from __future__ import annotations

import operator
import os
import time
from collections import defaultdict
from functools import lru_cache
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import ValidationError

from bench.interface import StageResult
from data import resolve_requests
from solvers import solve

from . import checks, evidence
from .compose import compose
from .explain import explain_llm, template
from .inrc2_model import build_model, decode
from .interpret import interpret as interpret_llm
from .llm import get_llm
from .spec import SOLVERS, ModelSpec, check_spec, default_spec, tidy

LABELS = {
    "intake": "요청 접수",
    "interpret": "요청 해석 (LLM)",
    "check_requests": "요청 검증",
    "clarify": "되묻기 (데모)",
    "compose_model": "모델 구성 (LLM)",
    "check_model": "모델 검증",
    "solve": "솔버 실행",
    "review": "근무표 검증",
    "diagnose": "원인 진단",
    "explain": "결과 설명 (LLM)",
    "approve": "승인",
}

# Interpretations kept between the two benchmark calls of one case (stage 1, then stage 2).
# Keyed by instance; a new stage-1 call starts a fresh session.
_SESSIONS: dict[str, dict[tuple, list[dict]]] = {}


def _key(raw: dict) -> tuple:
    speaker = raw.get("speaker") or {}
    return raw["request_id"], raw["received_on"], raw["text"], speaker.get("role"), speaker.get("nurse_id")


def default_solver() -> str:
    s = os.getenv("SOLVER", "cpsat")
    return s if s in SOLVERS else "cpsat"


class State(TypedDict, total=False):
    observation: dict
    mode: str                     # "bench" or "demo"
    memory: dict                  # accepted records by raw ID, scoped to this run/session
    default_solver: str
    use_rag: bool
    max_retries: int
    time_limit: float
    problem: str                  # "rostering" or "rerostering"
    instructions: list[str]       # head nurse texts (quotes must come from here)
    pending: list[dict]           # raw requests still to interpret
    drafts: list[dict]
    uncertain: dict
    failed: dict
    feedback: dict                # request_id -> problems shown on the next attempt
    questions: dict               # request_id -> question for the head nurse (demo)
    attempts: dict
    records: list[dict]           # all accepted normalized requests, receipt order
    new_records: list[dict]
    active: list[dict]
    dropped: list[str]
    knowledge_ids: list[str]
    tool_call: dict | None
    compose_feedback: list[str]
    spec: dict                    # checked ModelSpec, stored as plain data
    solver: str
    shortage: list
    solver_info: dict
    roster: list | None
    review: dict
    diagnosis: str
    code: str
    status: str
    message: str
    tool_calls: Annotated[list, operator.add]
    retries: Annotated[int, operator.add]
    llm_calls: Annotated[int, operator.add]
    tokens_in: Annotated[int, operator.add]
    tokens_out: Annotated[int, operator.add]


def _usage(u: dict) -> dict:
    return {"llm_calls": u["calls"], "tokens_in": u["in"], "tokens_out": u["out"]}


def _obs(state):
    return state["observation"], state["observation"]["instance"]


def _reroster_args(state) -> dict:
    obs = state["observation"]
    if state["problem"] == "rerostering":
        return {"previous_roster": obs["current_roster"], "as_of": obs["as_of"]}
    return {"previous_roster": None, "as_of": None}


# --------------------------------------------------------------------------- nodes
def _instructions(raws: list[dict]) -> list[str]:
    return [text for r in raws if (r.get("speaker") or {}).get("role") == "head_nurse"
            for text in [r["text"], *(qa["answer"] for qa in r.get("clarifications", []))]]


def intake(state: State) -> dict:
    obs, _ = _obs(state)
    problem = "rerostering" if obs.get("current_roster") else "rostering"
    raws = obs["requests"]
    return {"problem": problem,
            "pending": [r for r in raws if r["request_id"] not in state["memory"]],
            "instructions": _instructions(raws),
            "attempts": {}, "feedback": {}, "dropped": [], "knowledge_ids": [], "code": "ok"}


def interpret(state: State) -> dict:
    attempts = state["attempts"]
    if attempts.get("interpret", 0) > state["max_retries"]:
        return {"code": "fail", "status": "error",
                "message": state.get("message") or "요청 해석이 재시도 상한을 넘었습니다."}
    pending = state["pending"]
    questions = {}
    if state["mode"] == "demo":
        questions = {r["request_id"]: q for r in pending if (q := checks.demo_ambiguity(r))}
        pending = [r for r in pending if r["request_id"] not in questions]
    if not pending:
        return {"code": "ok", "drafts": [], "uncertain": questions, "failed": {}}
    _, inst = _obs(state)
    out = {"tool_calls": []}
    knowledge = evidence.NO_KNOWLEDGE
    if state["use_rag"]:
        knowledge, ids = evidence.interpretation_context(pending)
        out["tool_calls"] = ["rag_retrieve"]
        out["knowledge_ids"] = list(dict.fromkeys(state["knowledge_ids"] + ids))
    try:
        res = interpret_llm(get_llm(), pending, inst, knowledge, state.get("feedback") or {})
    except Exception as e:  # model setup and batch-level errors
        return {**out, "code": "fail", "status": "error", "message": f"LLM 호출 실패: {type(e).__name__}: {e}"[:300]}
    out.update(_usage(res["usage"]), retries=res["retries"])
    if res.get("error"):
        return {**out, "code": "fail", "status": "error", "message": f"LLM 호출 실패: {res['error']}"}
    return {**out, "code": "ok", "drafts": res["drafts"], "uncertain": {**questions, **res["uncertain"]},
            "failed": res["failed"]}


def check_requests(state: State) -> dict:
    obs, inst = _obs(state)
    memory = dict(state["memory"])
    raw_by_id = {r["request_id"]: r for r in state["pending"]}
    groups = defaultdict(list)
    for d in state.get("drafts") or []:
        b = checks.base_id(str(d.get("request_id")), set(raw_by_id))
        if b:
            groups[b].append(d)
    problems, new_records = {}, []
    for rid, raw in raw_by_id.items():
        if rid in (state.get("failed") or {}):
            problems[rid] = ("INVALID", [state["failed"][rid]])
        elif rid in (state.get("uncertain") or {}):
            problems[rid] = ("UNCLEAR", [state["uncertain"][rid]])
        else:
            status, records, msgs = checks.check_drafts(raw, groups[rid], inst)
            if status == "ok" and state["mode"] == "demo" and state["problem"] == "rerostering" and any(
                date < obs["as_of"] for record in records
                for date in record.get("replacement", record).get("dates", [])
            ):
                problems[rid] = ("UNCLEAR", [f"기준일 전 근무는 고정돼 있습니다. {obs['as_of']}부터 어느 날로 바꿀까요?"])
            elif status == "ok":
                memory[rid] = records
                new_records += records
            elif state["mode"] == "demo" and (question := checks.demo_question(msgs, inst)):
                problems[rid] = ("UNCLEAR", [question])
            else:
                problems[rid] = ("INVALID", msgs)
    out = {"memory": memory, "tool_calls": ["normalize_requests"],
           "new_records": (state.get("new_records") or []) + new_records}
    attempts = dict(state["attempts"])
    if problems:
        n = attempts.get("interpret", 0)
        pending = [raw_by_id[rid] for rid in problems]
        feedback = {rid: msgs for rid, (_, msgs) in problems.items()}
        if state["mode"] == "demo" and any(c == "UNCLEAR" for c, _ in problems.values()):
            questions = {rid: " / ".join(msgs) for rid, (c, msgs) in problems.items() if c == "UNCLEAR"}
            return {**out, "code": "UNCLEAR", "pending": pending, "feedback": feedback, "questions": questions}
        if n < state["max_retries"]:
            attempts["interpret"] = n + 1
            return {**out, "code": "INVALID", "pending": pending, "feedback": feedback,
                    "attempts": attempts, "retries": 1}
        # Only the non-interactive benchmark may leave out soft wishes.
        hard, dropped = [], list(state["dropped"])
        for rid, (_, msgs) in problems.items():
            if state["mode"] == "bench" and checks.droppable(groups[rid], raw_by_id[rid]):
                memory[rid] = []
                dropped.append(rid)
            else:
                hard.append(f"{rid}({'; '.join(msgs)[:120]})")
        if hard:
            attempts["interpret"] = n + 1
            return {**out, "code": "INVALID", "attempts": attempts, "pending": [], "dropped": dropped,
                    "message": "요청을 해석하지 못했습니다: " + ", ".join(hard)}
        out["dropped"] = dropped
    records = [rec for raw in obs["requests"] for rec in memory[raw["request_id"]]]
    try:
        active = resolve_requests(records)
    except ValueError as e:
        attempts["interpret"] = state["max_retries"] + 1
        return {**out, "code": "INVALID", "attempts": attempts, "pending": [],
                "message": f"요청 변경·취소 이력 오류: {e}"}
    out["tool_calls"] = out["tool_calls"] + ["resolve_requests"]
    return {**out, "code": "ok", "records": records, "active": active, "pending": []}


def clarify(state: State) -> dict:
    """Demo only: ask the head nurse, then interpret again with the question and answer."""
    attempts = dict(state["attempts"])
    attempts["clarify"] = attempts.get("clarify", 0) + 1
    if attempts["clarify"] > 2:
        attempts["interpret"] = state["max_retries"] + 1
        return {"attempts": attempts, "message": "되묻기 상한(2회)을 넘었습니다."}
    answers = interrupt({"type": "clarify", "questions": state["questions"]})
    # Keep the complete exchange with its raw request, independent of validation retries.
    updated = {}
    feedback = dict(state["feedback"])
    for raw in state["pending"]:
        rid = raw["request_id"]
        if rid in state["questions"] and (answer := (answers or {}).get(rid)):
            qa = {"question": state["questions"][rid], "answer": answer}
            updated[rid] = dict(raw, clarifications=[*raw.get("clarifications", []), qa])
            feedback.pop(rid, None)
    obs = state["observation"]
    requests = [updated.get(r["request_id"], r) for r in obs["requests"]]
    return {"attempts": attempts, "feedback": feedback, "questions": {}, "retries": 1,
            "observation": dict(obs, requests=requests), "instructions": _instructions(requests),
            "pending": [updated.get(r["request_id"], r) for r in state["pending"]]}


def compose_model(state: State) -> dict:
    attempts = state["attempts"]
    if attempts.get("compose", 0) > state["max_retries"]:
        return {"code": "fail", "status": "error",
                "message": "모델 구성이 재시도 상한을 넘었습니다: " + "; ".join(state.get("compose_feedback") or [])}
    obs, inst = _obs(state)
    problem, active = state["problem"], state["active"]
    out = {"tool_calls": []}
    knowledge = evidence.NO_KNOWLEDGE
    if state["use_rag"]:
        texts = state["instructions"] + [e["message"]["text"] for e in obs.get("new_events") or []]
        knowledge, ids = evidence.modeling_context(problem, texts)
        out["tool_calls"] = ["rag_retrieve"]
        out["knowledge_ids"] = list(dict.fromkeys(state["knowledge_ids"] + ids))
    try:
        res = compose(get_llm(), problem=problem, active=active, dropped=state["dropped"],
                      instructions=state["instructions"], default=default_spec(inst, problem, active),
                      default_solver=state["default_solver"], knowledge=knowledge,
                      feedback=state.get("compose_feedback") or [])
    except Exception as e:  # noqa: BLE001 - provider errors after client retries
        return {**out, "code": "fail", "status": "error", "message": f"LLM 호출 실패: {type(e).__name__}: {e}"[:300]}
    return {**out, **_usage(res["usage"]), "retries": res["retries"], "code": "ok", "tool_call": res["call"]}


def check_model(state: State) -> dict:
    _, inst = _obs(state)
    call = state.get("tool_call")
    errors, spec, solver = [], None, None
    if not call:
        errors.append("올바른 solve_roster 도구 호출이 정확히 한 개 필요합니다.")
    elif call.get("name") != "solve_roster":
        errors.append(f"허용되지 않은 도구입니다: {call.get('name')!r}. solve_roster만 쓸 수 있습니다.")
    elif not isinstance(call.get("args"), dict) or not isinstance(call["args"].get("spec"), dict):
        errors.append("solve_roster의 args와 args.spec은 JSON 객체여야 합니다.")
    else:
        args = call["args"]
        solver = args.get("solver") or state["default_solver"]
        if solver not in SOLVERS:
            errors.append(f"solver는 {list(SOLVERS)} 중 하나여야 합니다.")
        try:
            spec = ModelSpec.model_validate(tidy(args.get("spec")))
        except ValidationError as e:
            errors += [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:6]]
        else:
            errors += check_spec(spec, problem=state["problem"], instance=inst, active=state["active"],
                                 instructions=state["instructions"])
    if errors:
        attempts = dict(state["attempts"])
        attempts["compose"] = attempts.get("compose", 0) + 1
        return {"code": "INVALID", "compose_feedback": errors, "attempts": attempts, "retries": 1}
    # evidence lists knowledge IDs only; request IDs or unknown IDs written there are dropped
    spec.evidence = [e for e in spec.evidence if e in set(state["knowledge_ids"])]
    found = checks.check_shortage(inst, state["active"], **_reroster_args(state))
    if found:
        return {"code": "SHORTAGE", "spec": spec.model_dump(), "solver": solver, "shortage": found}
    return {"code": "ok", "spec": spec.model_dump(), "solver": solver, "shortage": []}


def solve_node(state: State) -> dict:
    _, inst = _obs(state)
    built = build_model(inst, state["active"], ModelSpec.model_validate(state["spec"]), **_reroster_args(state))
    calls, retries = ["solve_roster"], 0
    res = solve(built.model, state["solver"], state["time_limit"])
    if res.status == "ERROR" and state["solver"] != "cpsat":       # licence or install problem
        res = solve(built.model, "cpsat", state["time_limit"])
        calls.append("solve_roster")
        retries = 1
    if res.status == "ERROR":
        raise RuntimeError(f"솔버 오류: {res.message}")
    info = {"solver": res.solver, "status": res.status, "seconds": round(res.seconds, 2),
            "objective": res.objective, "size": built.model.size()}
    out = {"tool_calls": calls, "retries": retries, "solver_info": info}
    if res.status in ("OPTIMAL", "FEASIBLE"):
        return {**out, "code": "ok", "roster": decode(built, res.values),
                "status": "optimal" if res.status == "OPTIMAL" else "feasible"}
    if res.status == "INFEASIBLE":
        return {**out, "code": "INFEASIBLE"}
    return {**out, "code": "TIMEOUT", "status": "timeout", "roster": None,
            "message": f"{state['time_limit']:.0f}초 안에 근무표를 찾지 못했습니다 ({res.solver})."}


def review_node(state: State) -> dict:
    _, inst = _obs(state)
    rv = checks.review(state["roster"], inst, state["records"], **_reroster_args(state))
    out = {"tool_calls": ["validate_roster"], "review": rv}
    if not rv["valid"]:
        return {**out, "code": "FAILED", "status": "error", "roster": None,
                "message": f"근무표 검증 실패 (채택하지 않음): {rv['errors'][:3]}"}
    return {**out, "code": "ok"}


def diagnose(state: State) -> dict:
    found = state.get("shortage") or []
    if found:
        text = checks.describe_shortage(found)
    else:
        hard = [r["request_id"] for r in state["active"] if r["kind"] in ("unavailability", "coverage_change")]
        text = ("- 솔버가 해가 없음을 증명했습니다. 날짜별 인원 점검에서는 부족이 보이지 않아, "
                "금지 근무 전환·고정 배정·필수 요청이 함께 얽힌 것으로 보입니다."
                + (f" 관련 필수 요청: {', '.join(hard)}" if hard else ""))
    return {"code": "ok", "status": "infeasible", "roster": None, "diagnosis": text}


def explain(state: State) -> dict:
    if state["mode"] == "bench":
        return {"code": "ok", "message": template(state)}
    try:
        res = explain_llm(get_llm(), state)
        return {"code": "ok", "message": res["text"], **_usage(res["usage"])}
    except Exception:  # noqa: BLE001 - fall back to the template
        return {"code": "ok", "message": template(state)}


def approve(state: State) -> dict:
    if state["mode"] != "demo" or state.get("status") not in ("optimal", "feasible"):
        return {"code": "ok"}
    decision = interrupt({"type": "approve", "message": state["message"]})
    if decision in (True, "yes", "승인"):
        return {"code": "ok", "message": state["message"] + "\n- 수간호사 승인"}
    return {"code": "ok", "status": "error", "roster": None, "message": state["message"] + "\n- 수간호사 승인 보류"}


def route(state: State) -> str:
    return state["code"]


# --------------------------------------------------------------------------- graph
def build_graph(checkpointer=None):
    g = StateGraph(State)
    nodes = {"intake": intake, "interpret": interpret, "check_requests": check_requests, "clarify": clarify,
             "compose_model": compose_model, "check_model": check_model, "solve": solve_node,
             "review": review_node, "diagnose": diagnose, "explain": explain, "approve": approve}
    for name in LABELS:
        g.add_node(name, nodes[name])
    g.add_edge(START, "intake")
    g.add_edge("intake", "interpret")
    g.add_conditional_edges("interpret", route, {"ok": "check_requests", "fail": END})
    g.add_conditional_edges("check_requests", route, {
        "ok": "compose_model", "INVALID": "interpret", "UNCLEAR": "clarify"})
    g.add_edge("clarify", "interpret")
    g.add_conditional_edges("compose_model", route, {"ok": "check_model", "fail": END})
    g.add_conditional_edges("check_model", route, {
        "ok": "solve", "INVALID": "compose_model", "SHORTAGE": "diagnose"})
    g.add_conditional_edges("solve", route, {
        "ok": "review", "INFEASIBLE": "diagnose", "TIMEOUT": END})
    g.add_conditional_edges("review", route, {"ok": "explain", "FAILED": END})
    g.add_edge("diagnose", "explain")
    g.add_edge("explain", "approve")
    g.add_edge("approve", END)
    return g.compile(checkpointer=checkpointer)


@lru_cache(maxsize=1)
def _bench_app():
    return build_graph()


def initial_state(observation: dict, *, mode: str, use_rag: bool, max_retries: int, time_limit: float,
                  memory: dict | None = None, solver: str | None = None) -> dict:
    return {"observation": observation, "mode": mode, "memory": memory or {}, "default_solver": solver or default_solver(),
            "use_rag": use_rag, "max_retries": int(max_retries),
            "time_limit": float(time_limit), "tool_calls": [], "retries": 0, "llm_calls": 0,
            "tokens_in": 0, "tokens_out": 0}


def to_result(state: dict, elapsed: float) -> StageResult:
    status = state.get("status") or "error"
    obs = state["observation"]
    memory = state.get("memory", {})
    parsed = state.get("records")
    if parsed is None:          # stopped before every request was accepted: report what was
        parsed = [rec for raw in obs["requests"] for rec in memory.get(raw["request_id"], [])]
    price_in = float(os.getenv("LLM_PRICE_IN_PER_M", "0"))
    price_out = float(os.getenv("LLM_PRICE_OUT_PER_M", "0"))
    tin, tout = state.get("tokens_in", 0), state.get("tokens_out", 0)
    return StageResult(
        roster=state.get("roster") if status in ("ok", "optimal", "feasible") else None,
        status=status, parsed_requests=parsed, message=state.get("message", ""),
        retry_count=state.get("retries", 0), tool_calls=state.get("tool_calls", []),
        elapsed_sec=round(elapsed, 2), prompt_tokens=tin, completion_tokens=tout,
        estimated_cost_usd=round((tin * price_in + tout * price_out) / 1e6, 6))


def run_agent(observation: dict, gold_requests=None, time_limit: float = 15.0, *,
              use_rag: bool = True, max_retries: int = 2) -> StageResult:
    """Benchmark runner (bench/run_bench.py RunnerFn). gold_requests is never used."""
    del gold_requests
    t0 = time.perf_counter()
    iid = observation["instance"]["instance_id"]
    previous = _SESSIONS.get(iid, {}) if observation.get("current_roster") else {}
    memory = {r["request_id"]: previous[_key(r)] for r in observation["requests"] if _key(r) in previous}
    state = initial_state(observation, mode="bench", use_rag=use_rag, max_retries=max_retries,
                          time_limit=time_limit, memory=memory)
    try:
        out = _bench_app().invoke(state, {"recursion_limit": 60})
    except Exception as e:  # noqa: BLE001 - report, never crash the benchmark
        state.update(status="error", message=f"{type(e).__name__}: {e}"[:500])
        return to_result(state, time.perf_counter() - t0)
    _SESSIONS[iid] = {_key(r): out["memory"][r["request_id"]] for r in observation["requests"]
                      if r["request_id"] in out["memory"]}
    return to_result(out, time.perf_counter() - t0)


def to_mermaid(app) -> str:
    """Plain Mermaid without the HTML and style lines that draw_mermaid() adds."""
    graph = app.get_graph()
    name = {START: "start", END: "finish"}
    label = {START: "시작", END: "종료", **LABELS}
    lines = ["flowchart TD"]
    for node in graph.nodes:
        shape = '(["{}"])' if node in (START, END) else '["{}"]'
        lines.append(f"    {name.get(node, node)}{shape.format(label[node])}")
    order = [START, *LABELS, END]
    edges = []
    for e in graph.edges:
        code = e.data if e.conditional and e.data and e.data != "ok" else ""
        edges.append((order.index(e.source), bool(code), order.index(e.target), e, code))
    for _, _, _, e, code in sorted(edges, key=lambda x: x[:3]):
        src, dst = name.get(e.source, e.source), name.get(e.target, e.target)
        lines.append(f"    {src} -->|{code}| {dst}" if code else f"    {src} --> {dst}")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(to_mermaid(build_graph()))
