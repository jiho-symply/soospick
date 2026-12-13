"""Local Gradio demo: python -m demo.app  (then open http://127.0.0.1:7860)

Runs the benchmark's LangGraph pipeline (agent/pipeline.py) in demo mode: the agent asks the
head nurse when a request is unclear, and a roster is adopted only after approval.
Stage 1 plans the month from the data set's requests. Once a roster is approved, a message or
a scenario event starts a rerostering run from the chosen date; earlier days stay frozen.
"""
from __future__ import annotations

import html
import os
import uuid
from collections import Counter
from datetime import date

import gradio as gr
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent import llm as L
from agent import pipeline as P
from agent.spec import SOLVERS, default_spec
from data import generate_scenario, get_observation, load_instance, load_scenario
from data.instances import days_between

INSTANCES = ["inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"]
SCENARIOS = ["compound_disruption", "single_sick", "advance_notice", "infeasible_shortage"]
SHORT = {"Early": "E", "Day": "D", "Late": "L", "Night": "N"}
COLORS = {"Early": "#fde68a", "Day": "#fed7aa", "Late": "#bfdbfe", "Night": "#c4b5fd"}
OFF_COLOR = "#f3f4f6"
WEEK = "월화수목금토일"
YES = {"승인", "예", "네", "yes", "y", "ok"}
REQ_COLS = ["요청", "종류", "간호사", "날짜", "근무조", "자격·증감", "강도", "이번 실행"]

APP = P.build_graph(InMemorySaver())


# --------------------------------------------------------------------------- data
def scenario_case(iid: str, scenario_id: str, seed) -> dict:
    if not scenario_id:
        return {"instance_id": iid, "events": []}
    return generate_scenario(iid, scenario_id, int(seed))


def reroster_dates(iid: str) -> list[str]:
    inst = load_instance(iid)
    return days_between(inst["start_date"], inst["end_date"])[1:]


def default_as_of(iid: str, scenario_id: str, seed) -> str:
    events = scenario_case(iid, scenario_id, seed)["events"]
    return events[0]["announced_on"] if events else reroster_dates(iid)[11]


def speakers(iid: str) -> list[tuple[str, str]]:
    nurses = load_instance(iid)["nurses"]
    return [("수간호사", "head_nurse")] + [(f"{n['name']} ({n['nurse_id']})", n["nurse_id"]) for n in nurses]


def scenario_choices() -> list[tuple[str, str]]:
    return [("사건 없음 (직접 입력만)", "")] + [(f"{s}: {load_scenario(s)['description']}", s) for s in SCENARIOS]


# --------------------------------------------------------------------------- views
def _cell(row: dict | None) -> tuple:
    if not row or row.get("shift") not in SHORT:
        return None, None
    return row["shift"], row.get("skill")


def roster_html(iid: str, roster: list | None, prev: list | None = None, as_of: str | None = None) -> str:
    if not roster:
        return "<p style='color:#666'>아직 근무표가 없습니다.</p>"
    inst = load_instance(iid)
    dates = days_between(inst["start_date"], inst["end_date"])
    now = {(r["nurse_id"], r["date"]): _cell(r) for r in roster}
    before = {(r["nurse_id"], r["date"]): _cell(r) for r in prev or []}
    head = []
    for d in dates:
        dd = date.fromisoformat(d)
        style = ("background:#d1d5db;color:#555" if as_of and d < as_of
                 else "color:#b91c1c" if dd.weekday() >= 5 else "")
        head.append(f"<th style='{style}'>{dd.day}<br>{WEEK[dd.weekday()]}</th>")
    rows, changed = [], 0
    for n in inst["nurses"]:
        nid, tds, work, nights = n["nurse_id"], [], 0, 0
        for d in dates:
            s, k = now.get((nid, d), (None, None))
            diff = prev is not None and before.get((nid, d), (None, None)) != (s, k)
            changed += diff
            work += s is not None
            nights += s == "Night"
            border = "outline:2px solid #dc2626;outline-offset:-2px;" if diff else ""
            title = f"{s} / {k}" if s else "휴무"
            tds.append(f"<td title='{title}' style='background:{COLORS.get(s, OFF_COLOR)};{border}'>{SHORT.get(s, '')}</td>")
        rows.append(f"<tr><th>{html.escape(n['name'])} <small>{nid}</small></th>{''.join(tds)}"
                    f"<td>{work}</td><td>{nights}</td></tr>")
    legend = "E Early · D Day · L Late · N Night · 빈칸 휴무 · 칸에 마우스를 올리면 자격 표시"
    if as_of:
        legend += " · 회색 날짜 = 고정된 과거"
    if prev is not None:
        legend += f" · 빨간 테두리 = 기존 표에서 바뀐 칸 {changed}개 (근무조 또는 자격)"
    return ("<style>.rt{border-collapse:collapse;width:auto!important}"
            ".rt td,.rt th{border:1px solid #9ca3af;padding:1px 4px;text-align:center;font-size:11px;"
            "white-space:nowrap;min-width:0!important}.rt td{color:#111!important;font-weight:600}</style>"
            f"<table class='rt'><tr><th></th>{''.join(head)}<th>근무</th><th>N</th></tr>{''.join(rows)}</table>"
            f"<p><small>{legend}</small></p>")


def _fmt(x, digits=2):
    return "—" if x is None else (f"{x:.{digits}f}" if isinstance(x, float) else str(x))


def info_md(v: dict | None, trace: list[str]) -> str:
    if not v:
        return ""
    problem = v.get("problem")
    head = f"**상태** `{v.get('status') or '진행 중'}` · " + ("재편성" if problem == "rerostering" else "신규 편성")
    if problem == "rerostering":
        head += f" · 기준일 {v['observation']['as_of']} (이전 날짜 고정)"
    lines = [head,
             f"**LLM** {L.model_label()} · 호출 {v.get('llm_calls', 0)}회 · 토큰 {v.get('tokens_in', 0)}/"
             f"{v.get('tokens_out', 0)} · 재시도 {v.get('retries', 0)}회"]
    tools = Counter(v.get("tool_calls") or [])
    if tools:
        lines.append("**도구 호출** " + ", ".join(f"{k} {n}회" for k, n in tools.items()))
    spec = v.get("spec")
    if spec:
        base = default_spec(v["observation"]["instance"], problem, v.get("active") or []).objective
        diff = [f"{k} {base.get(k)}→{w}" for k, w in spec["objective"].items() if base.get(k) != w]
        opts = [f"{k}={o.get('value', o.get('target'))} (\"{o['quote']}\")"
                for k, o in (spec.get("options") or {}).items() if o]
        lines.append("**모델 사양** 가중치 " + (", ".join(diff) if diff else "기본값 그대로")
                     + (" · 선택 요소 " + ", ".join(opts) if opts else "")
                     + f" · 솔버 {v.get('solver')}" + (f" · 근거 {', '.join(spec['evidence'])}" if spec.get("evidence") else ""))
    si = v.get("solver_info")
    if si:
        lines.append(f"**솔버 결과** {si['solver']} {si['status']} {si['seconds']}초 · 변수 {si['size']['vars']} · "
                     f"제약 {si['size']['rows']}")
    rv = v.get("review")
    if rv and rv.get("valid"):
        lines.append(f"**독립 검증** 필수 위반 0 · soft 비용 {_fmt(rv.get('soft_total'))}"
                     + (f" · 바뀐 칸 {rv['changes_from_base']}" if rv.get("changes_from_base") is not None else "")
                     + f" · 나이트 편차 {_fmt(rv.get('night_std'))} · 주말 편차 {_fmt(rv.get('weekend_std'))}")
    elif rv:
        lines.append(f"**독립 검증** 실패: {rv.get('errors')}")
    if v.get("dropped"):
        lines.append("**뺀 희망 요청** " + ", ".join(v["dropped"]))
    if v.get("knowledge_ids"):
        lines.append("**검색한 지식** " + ", ".join(v["knowledge_ids"]))
    if trace:
        lines.append("**경로** " + " → ".join(trace))
    return "\n\n".join(lines)


def _days(ds) -> str:
    return ", ".join(f"{int(d[5:7])}/{int(d[8:])}" for d in ds or [])


def requests_rows(v: dict | None) -> list[list]:
    if not v:
        return []
    recs = v.get("active") if v.get("active") is not None else v.get("new_records") or []
    new = {r["request_id"] for r in v.get("new_records") or []}
    rows = []
    for r in recs:
        extra = r.get("skill") or ""
        if r.get("delta") is not None:
            extra = f"{extra} {r['delta']:+d}"
        rows.append([r["request_id"], r["kind"], r.get("nurse_id") or "", _days(r.get("dates")),
                     ", ".join(r.get("shifts") or []), extra, r.get("strength") or "",
                     "새로 해석" if r["request_id"] in new else ""])
    return rows


# --------------------------------------------------------------------------- session
def new_session(iid: str) -> dict:
    return {"iid": iid, "roster": None, "prev": None, "as_of": None, "extras": [], "n": 0,
            "thread": None, "waiting": None, "values": None, "trace": [], "view": (None, None, None),
            "compare": None}


def _say(text: str) -> dict:
    return {"role": "assistant", "content": text}


def _outputs(sess, history, live: bool = False):
    roster, prev, as_of = sess["view"]
    waiting = (sess.get("waiting") or {}).get("type")
    trace = sess.get("trace") or []
    return (history, sess,
            gr.update() if live else roster_html(sess["iid"], roster, prev, as_of),
            "**진행 중** " + " → ".join(trace) if live else info_md(sess.get("values"), trace),
            gr.update() if live else requests_rows(sess.get("values")),
            "", gr.update(visible=waiting == "approve"))


def _start(sess, scenario_id, seed, as_of, solver, tl, rag):
    """Observation for the next run: stage 1 without an approved roster, otherwise stage 2."""
    os.environ["SOLVER"] = solver
    iid = sess["iid"]
    inst = load_instance(iid)
    case = scenario_case(iid, scenario_id, seed)
    if sess["roster"] is None:
        obs = get_observation(case, inst["start_date"])
    else:
        obs = get_observation(case, as_of, sess["roster"])
    extras = [dict(r) for r in sess["extras"] if r["received_on"] <= obs["as_of"]]
    obs["requests"] += extras
    obs["new_events"] += [{"event_id": r["request_id"], "announced_on": r["received_on"], "message": dict(r)}
                          for r in extras if r["received_on"] == obs["as_of"]]
    sess["thread"] = uuid.uuid4().hex
    sess["trace"] = []
    sess["run"] = {"base": sess["roster"], "as_of": None if sess["roster"] is None else as_of}
    state = P.initial_state(obs, mode="demo", use_rag=bool(rag), max_retries=2, time_limit=float(tl),
                            keep_memory=True)
    return state


def _drive(sess, history, inp):
    """Stream the graph, updating the trace after every node; then read where it stopped."""
    config = {"configurable": {"thread_id": sess["thread"]}, "recursion_limit": 60}
    history = history + [_say("진행 중…")]
    try:
        for chunk in APP.stream(inp, config, stream_mode="updates"):
            for node in chunk:
                if node in P.LABELS:
                    sess["trace"].append(P.LABELS[node])
            history[-1] = _say("진행 중: " + " → ".join(sess["trace"]))
            yield _outputs(sess, history, live=True)
    except Exception as e:  # noqa: BLE001 - show the error, keep the session
        sess["waiting"] = None
        history[-1] = _say(f"오류: {type(e).__name__}: {str(e)[:300]}")
        yield _outputs(sess, history)
        return
    snap = APP.get_state(config)
    v = snap.values
    sess["values"] = v
    waiting = next((t.interrupts[0].value for t in snap.tasks if t.interrupts), None)
    sess["waiting"] = waiting
    run = sess.get("run") or {}
    if v.get("problem") == "rerostering" and v.get("roster"):
        sess["compare"] = {k: v.get(k) for k in ("observation", "active", "records", "spec", "solver", "roster",
                                                  "review", "status")}
    if waiting and waiting["type"] == "clarify":
        qs = "\n".join(f"- [{rid}] {q}" for rid, q in waiting["questions"].items())
        history[-1] = _say(f"확인이 필요합니다:\n{qs}\n\n답을 입력하면 이어서 해석합니다.")
    elif waiting and waiting["type"] == "approve":
        sess["view"] = (v.get("roster"), run.get("base"), run.get("as_of"))
        history[-1] = _say(waiting["message"] + "\n\n이 근무표를 채택할까요? 아래 **승인** 또는 **보류**를 누르세요.")
    else:
        status = v.get("status") or "error"
        if status in ("optimal", "feasible") and v.get("roster"):
            sess["prev"], sess["roster"], sess["as_of"] = run.get("base"), v["roster"], run.get("as_of")
            sess["view"] = (sess["roster"], sess["prev"], sess["as_of"])
            text = "승인했습니다. 이 근무표를 기준으로 재편성할 수 있습니다." if inp.__class__ is Command else v.get("message", "")
        else:
            sess["view"] = (sess["roster"], sess["prev"], sess["as_of"])
            text = v.get("message") or f"[{status}]"
            if sess["roster"] is not None and status != "infeasible":
                text += "\n\n(기존 근무표를 유지합니다.)"
        history[-1] = _say(text)
    yield _outputs(sess, history)


# --------------------------------------------------------------------------- handlers
def on_send(msg, history, sess, scenario_id, seed, as_of, speaker, solver, tl, rag):
    msg = (msg or "").strip()
    if not msg:
        yield _outputs(sess, history)
        return
    history = history + [{"role": "user", "content": msg}]
    waiting = sess.get("waiting")
    if waiting and waiting["type"] == "approve":
        yield from _drive(sess, history, Command(resume=msg.lower() in YES))
        return
    if waiting and waiting["type"] == "clarify":
        yield from _drive(sess, history, Command(resume={rid: msg for rid in waiting["questions"]}))
        return
    inst = load_instance(sess["iid"])
    sess["n"] += 1
    sess["extras"].append({
        "request_id": f"U{sess['n']:03d}",
        "received_on": inst["start_date"] if sess["roster"] is None else as_of,
        "speaker": {"role": "head_nurse"} if speaker == "head_nurse" else {"role": "nurse", "nurse_id": speaker},
        "text": msg})
    yield from _drive(sess, history, _start(sess, scenario_id, seed, as_of, solver, tl, rag))


def on_plan(history, sess, solver, tl, rag):
    """Stage 1 from the data set's requests (plus messages typed before the first roster)."""
    sess.update(roster=None, prev=None, as_of=None, waiting=None, compare=None)
    history = history + [{"role": "user", "content": "(신규 편성 실행)"}]
    yield from _drive(sess, history, _start(sess, "", 0, None, solver, tl, rag))


def on_reroster(history, sess, scenario_id, seed, as_of, solver, tl, rag):
    if sess["roster"] is None:
        yield _outputs(sess, history + [_say("먼저 신규 편성을 승인해야 재편성할 수 있습니다.")])
        return
    if sess.get("waiting"):
        yield _outputs(sess, history + [_say("지금 진행 중인 질문이나 승인부터 답해 주세요.")])
        return
    history = history + [{"role": "user", "content": f"(재편성 실행: 기준일 {as_of}, 사건 {scenario_id or '없음'})"}]
    yield from _drive(sess, history, _start(sess, scenario_id, seed, as_of, solver, tl, rag))


def on_decide(decision: bool):
    def handler(history, sess):
        if (sess.get("waiting") or {}).get("type") != "approve":
            yield _outputs(sess, history)
            return
        history = history + [{"role": "user", "content": "승인" if decision else "보류"}]
        yield from _drive(sess, history, Command(resume=decision))
    return handler


def on_instance(iid, scenario_id, seed):
    P._SESSIONS.pop(iid, None)
    sess = new_session(iid)
    return ([], sess, roster_html(iid, None), "", [], "", gr.update(visible=False),
            gr.update(choices=speakers(iid), value="head_nurse"),
            gr.update(choices=reroster_dates(iid), value=default_as_of(iid, scenario_id, seed)))


# --------------------------------------------------------------------------- layout
EXAMPLES = [
    "간호사012 선생님이 오늘부터 3일 동안 병가입니다. 모든 근무에서 빼 주세요.",
    "20일 나이트(Night) 근무에서 Nurse 자격 최소 인원을 1명 늘려 주세요.",
    "기존 근무표에서 바뀌는 칸은 8칸 이내로 해 주세요.",
    "나이트 근무가 한 사람에게 몰리지 않게 해 주세요.",
]


def build() -> gr.Blocks:
    from .compare import panel

    iid0 = INSTANCES[0]
    with gr.Blocks(title="soospick") as app:
        gr.Markdown("## soospick · 간호사 근무표 에이전트 (INRC-II 기반 합성 데이터)\n"
                    "1) **신규 편성**으로 데이터의 요청을 해석해 한 달 근무표를 만들고 승인합니다. "
                    "2) 기준일을 고르고 요청을 보내거나 **재편성**을 누르면, 기준일 이전은 고정한 채 다시 짭니다.")
        sess = gr.State(new_session(iid0))
        with gr.Row():
            with gr.Column(scale=2):
                with gr.Row():
                    iid = gr.Dropdown(INSTANCES, value=iid0, label="병동")
                    solver = gr.Dropdown(list(SOLVERS), value=P.default_solver(), label="기본 솔버")
                    tl = gr.Number(value=15, precision=0, minimum=5, maximum=120, label="솔버 시간(초)")
                    rag = gr.Checkbox(value=True, label="지식 검색")
                with gr.Row():
                    scenario = gr.Dropdown(scenario_choices(), value="compound_disruption", label="시나리오 사건")
                    seed = gr.Number(value=42, precision=0, label="시드")
                    as_of = gr.Dropdown(reroster_dates(iid0), value=default_as_of(iid0, "compound_disruption", 42),
                                        label="재편성 기준일")
                with gr.Row():
                    plan = gr.Button("1단계 신규 편성", variant="primary")
                    reroster = gr.Button("2단계 재편성")
                chat = gr.Chatbot(height=420, label="대화")
                with gr.Row(visible=False) as approve_row:
                    yes = gr.Button("승인", variant="primary")
                    no = gr.Button("보류")
                speaker = gr.Dropdown(speakers(iid0), value="head_nurse", label="보내는 사람")
                box = gr.Textbox(placeholder="요청을 입력하고 Enter (되묻기에는 답을 입력)", label="요청", lines=1)
                gr.Examples(EXAMPLES, inputs=box)
                reset = gr.Button("새로 시작")
            with gr.Column(scale=3):
                roster = gr.HTML(roster_html(iid0, None))
                info = gr.Markdown()
                reqs = gr.Dataframe(headers=REQ_COLS, value=[], label="해석된 요청 (유효한 것)", wrap=True,
                                    max_height=320)
        panel(sess, tl, roster_html)
        outs = [chat, sess, roster, info, reqs, box, approve_row]
        common = [scenario, seed, as_of, solver, tl, rag]
        send_args = [box, chat, sess, scenario, seed, as_of, speaker, solver, tl, rag]
        box.submit(on_send, send_args, outs)
        plan.click(on_plan, [chat, sess, solver, tl, rag], outs)
        reroster.click(on_reroster, [chat, sess, *common], outs)
        yes.click(on_decide(True), [chat, sess], outs)
        no.click(on_decide(False), [chat, sess], outs)
        iid.change(on_instance, [iid, scenario, seed], [*outs, speaker, as_of])
        reset.click(on_instance, [iid, scenario, seed], [*outs, speaker, as_of])
        for ctrl in (scenario, seed):
            ctrl.change(lambda i, s, n: gr.update(value=default_as_of(i, s, n)), [iid, scenario, seed], as_of)
    return app


if __name__ == "__main__":
    build().launch(server_name="127.0.0.1", server_port=int(os.getenv("DEMO_PORT", "7860")),
                   inbrowser=os.getenv("DEMO_OPEN") == "1")
