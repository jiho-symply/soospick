"""Free-typing tab: build a small ward, then plan and replan it with requests typed in the chat.

Runs the pipeline in demo mode: the agent asks the head nurse when a request is unclear, and a
roster is adopted only after approval. After approval, each new message replans from the
chosen date; earlier days stay frozen.
"""
from __future__ import annotations

import os
import uuid

import gradio as gr
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent import pipeline as P
from agent.spec import SOLVERS

from .progress import Tracker, run_live
from .views import info_md, requests_rows, roster_html, REQ_COLS
from .ward import END, START, TYPE_NOTE, build_ward, observe, suggestions, type_of, ward_md
from data.instances import days_between

APP = P.build_graph(InMemorySaver())
DEFAULT = {"책임": 2, "일반": 6, "보조": 2}
YES = {"승인", "예", "네", "yes", "y", "ok"}
AS_OF0 = "2027-02-08"


def new_session(inst: dict | None, note: str = "") -> dict:
    if inst is not None:                         # own ID per session: interpretation memory is per instance
        inst = dict(inst, instance_id=f"demo_ward_{uuid.uuid4().hex[:8]}")
    return {"inst": inst, "note": note, "roster": None, "prev": None, "as_of": None, "extras": [], "n": 0,
            "thread": None, "waiting": None, "values": None, "view": (None, None, None), "compare": None,
            "tips": suggestions(inst) if inst else []}


def speakers(inst: dict | None) -> list[tuple[str, str]]:
    if not inst:
        return [("수간호사", "head_nurse")]
    return [("수간호사", "head_nurse")] + [(f"{n['name']} ({type_of(inst, n['nurse_id'])})", n["nurse_id"])
                                         for n in inst["nurses"]]


def _say(text: str) -> dict:
    return {"role": "assistant", "content": text}


def _outputs(sess, history):
    roster, prev, as_of = sess["view"]
    waiting = (sess.get("waiting") or {}).get("type")
    return (history, sess, roster_html(sess["inst"], roster, prev, as_of), info_md(sess.get("values")),
            requests_rows(sess.get("values")), "", gr.update(visible=waiting == "approve"))


def _live(sess, history):
    return history, sess, gr.update(), gr.update(), gr.update(), gr.update(), gr.update(visible=False)


def _start(sess, as_of, solver, tl, rag, new_ids=()):
    """Stage 1 until a roster is approved, then replanning from as_of."""
    os.environ["SOLVER"] = solver
    inst = sess["inst"]
    if sess["roster"] is None:
        obs = observe(inst, sess["extras"], START, None, set(new_ids))
    else:
        obs = observe(inst, sess["extras"], as_of, sess["roster"], set(new_ids))
    sess["thread"] = uuid.uuid4().hex
    sess["run"] = {"base": sess["roster"], "as_of": None if sess["roster"] is None else as_of}
    return P.initial_state(obs, mode="demo", use_rag=bool(rag), max_retries=2, time_limit=float(tl),
                           keep_memory=True)


def _drive(sess, history, inp):
    """Run the graph with a live step timeline in the chat; then read where it stopped."""
    config = {"configurable": {"thread_id": sess["thread"]}, "recursion_limit": 60}
    tracker = Tracker()
    history = history + [tracker.message()]
    slot = len(history) - 1
    try:
        for _ in run_live(APP, inp, config, tracker):
            history[slot] = tracker.message()
            yield _live(sess, history)
    except Exception as e:  # noqa: BLE001 - show the error, keep the session
        history[slot] = tracker.message()
        sess["waiting"] = None
        yield _outputs(sess, history + [_say(f"오류: {type(e).__name__}: {str(e)[:300]}")])
        return
    history[slot] = tracker.message()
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
        text = f"확인이 필요합니다:\n{qs}\n\n답을 입력하면 이어서 해석합니다."
    elif waiting and waiting["type"] == "approve":
        sess["view"] = (v.get("roster"), run.get("base"), run.get("as_of"))
        text = waiting["message"] + "\n\n이 근무표를 채택할까요? 아래 **승인** 또는 **보류**를 누르세요."
    else:
        status = v.get("status") or "error"
        if status in ("optimal", "feasible") and v.get("roster"):
            sess["prev"], sess["roster"], sess["as_of"] = run.get("base"), v["roster"], run.get("as_of")
            sess["view"] = (sess["roster"], sess["prev"], sess["as_of"])
            text = ("승인했습니다. 이제 기준일을 고르고 요청을 보내면 그날부터 다시 짭니다."
                    if isinstance(inp, Command) else v.get("message", ""))
        else:
            sess["view"] = (sess["roster"], sess["prev"], sess["as_of"])
            text = v.get("message") or f"[{status}]"
            if sess["roster"] is not None and status != "infeasible":
                text += "\n\n(기존 근무표를 유지합니다.)"
    yield _outputs(sess, history + [_say(text)])


# --------------------------------------------------------------------------- handlers
def on_send(msg, history, sess, as_of, speaker, solver, tl, rag):
    msg = (msg or "").strip()
    if not msg or not sess.get("inst"):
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
    sess["n"] += 1
    rid = f"U{sess['n']:03d}"
    sess["extras"].append({
        "request_id": rid,
        "received_on": START if sess["roster"] is None else as_of,
        "speaker": {"role": "head_nurse"} if speaker == "head_nurse" else {"role": "nurse", "nurse_id": speaker},
        "text": msg})
    yield from _drive(sess, history, _start(sess, as_of, solver, tl, rag, {rid}))


def on_plan(history, sess, solver, tl, rag):
    """Stage 1 from the requests typed so far (none is fine: contracts and staffing only)."""
    if not sess.get("inst"):
        yield _outputs(sess, history)
        return
    sess.update(roster=None, prev=None, as_of=None, waiting=None, compare=None)
    n = sum(r["received_on"] == START for r in sess["extras"])
    history = history + [{"role": "user", "content": f"(신규 편성 실행 · 요청 {n}건)"}]
    yield from _drive(sess, history, _start(sess, None, solver, tl, rag))


def on_decide(decision: bool):
    def handler(history, sess):
        if (sess.get("waiting") or {}).get("type") != "approve":
            yield _outputs(sess, history)
            return
        history = history + [{"role": "user", "content": "승인" if decision else "보류"}]
        yield from _drive(sess, history, Command(resume=decision))
    return handler


def _fresh(sess):
    P._SESSIONS.pop((sess.get("inst") or {}).get("instance_id"), None)
    return ([], sess, roster_html(sess["inst"], None), "", [], "", gr.update(visible=False),
            ward_md(sess["inst"], sess["note"]) if sess["inst"] else f"⚠️ {sess['note']}",
            gr.update(choices=speakers(sess["inst"]), value="head_nurse"),
            gr.update(choices=[t[0] for t in sess["tips"]], value=None))


def on_build(head, regular, aide, sess):
    inst, note = build_ward({"책임": head, "일반": regular, "보조": aide})
    if inst is None:
        gr.Warning(note)
        return (gr.update(), sess, gr.update(), gr.update(), gr.update(), gr.update(), gr.update(),
                f"⚠️ {note}\n\n" + (ward_md(sess["inst"], sess["note"]) if sess.get("inst") else ""),
                gr.update(), gr.update())
    P._SESSIONS.pop((sess.get("inst") or {}).get("instance_id"), None)
    return _fresh(new_session(inst, note))


def on_reset(sess):
    return _fresh(new_session(sess["inst"], sess["note"]))


def on_tip(label, sess):
    hit = next((t for t in sess.get("tips") or [] if t[0] == label), None)
    if not hit:
        return gr.update(), gr.update(), gr.update(value=None)
    _, speaker, text = hit
    return gr.update(value=speaker), text, gr.update(value=None)


# --------------------------------------------------------------------------- layout
def build() -> None:
    from .compare import panel

    inst0, note0 = build_ward(DEFAULT)
    sess0 = new_session(inst0, note0)
    sess = gr.State(sess0)
    gr.Markdown("작은 병동을 만들고 요청을 직접 써 보는 탭입니다. **1단계 신규 편성** → **승인** 후, "
                "기준일을 고르고 요청을 보내면 그날 이후만 다시 짭니다. 요청이 모호하면 에이전트가 되묻습니다.")
    with gr.Row():
        with gr.Column(scale=2):
            with gr.Accordion("병동 구성", open=True):
                with gr.Row():
                    head = gr.Number(value=DEFAULT["책임"], precision=0, minimum=0, maximum=6, label="책임간호사")
                    regular = gr.Number(value=DEFAULT["일반"], precision=0, minimum=0, maximum=16, label="일반간호사")
                    aide = gr.Number(value=DEFAULT["보조"], precision=0, minimum=0, maximum=6, label="보조인력")
                gr.Markdown("<small>" + " · ".join(TYPE_NOTE.values()) + ". 이름은 간호사1, 간호사2 … 순서로 "
                            "붙습니다. 규칙·계약·필요 인원은 INRC-II 기본값으로 자동 설정합니다.</small>")
                make = gr.Button("병동 만들기")
                ward = gr.Markdown(ward_md(inst0, note0))
            with gr.Row():
                solver = gr.Dropdown(list(SOLVERS), value=P.default_solver(), label="기본 솔버")
                tl = gr.Number(value=15, precision=0, minimum=5, maximum=120, label="솔버 시간(초)")
                rag = gr.Checkbox(value=True, label="지식 검색")
            with gr.Row():
                plan = gr.Button("1단계 신규 편성", variant="primary")
                as_of = gr.Dropdown(days_between(START, END)[1:], value=AS_OF0,
                                    label="재편성 기준일 (승인 뒤 보내는 요청에 적용)")
            chat = gr.Chatbot(height=460, label="대화")
            with gr.Row(visible=False) as approve_row:
                yes = gr.Button("승인", variant="primary")
                no = gr.Button("보류")
            tips = gr.Radio([t[0] for t in sess0["tips"]], value=None, label="추천 요청 (누르면 입력창에 채워집니다)")
            speaker = gr.Dropdown(speakers(inst0), value="head_nurse", label="보내는 사람")
            box = gr.Textbox(placeholder="요청을 입력하고 Enter (되묻기에는 답을 입력)", label="요청", lines=1)
            reset = gr.Button("대화 새로 시작 (병동 유지)")
        with gr.Column(scale=3):
            roster = gr.HTML(roster_html(inst0, None))
            info = gr.Markdown()
            reqs = gr.Dataframe(headers=REQ_COLS, value=[], label="해석된 요청 (유효한 것)", wrap=True, max_height=320)
            panel(sess, tl, roster_html)
    outs = [chat, sess, roster, info, reqs, box, approve_row]
    fresh_outs = [*outs, ward, speaker, tips]
    box.submit(on_send, [box, chat, sess, as_of, speaker, solver, tl, rag], outs)
    plan.click(on_plan, [chat, sess, solver, tl, rag], outs)
    yes.click(on_decide(True), [chat, sess], outs)
    no.click(on_decide(False), [chat, sess], outs)
    make.click(on_build, [head, regular, aide, sess], fresh_outs)
    reset.click(on_reset, [sess], fresh_outs)
    tips.input(on_tip, [tips, sess], [speaker, box, tips])
