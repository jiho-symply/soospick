"""Free-typing tab: build a small ward, collect requests in a list, then plan or replan once.

Requests typed here are only queued; nothing is solved until the run button is pressed, so
several requests go into one optimization. Runs the pipeline in demo mode: the agent asks the
head nurse when a request is unclear, and a roster is adopted only after approval. After
approval, the next run replans from the chosen date with the queued requests; earlier days
stay frozen. Every adopted roster is kept as a version, so any two can be compared cell by cell.
"""
from __future__ import annotations

import os
import uuid
from datetime import date, timedelta

import gradio as gr
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent import pipeline as P
from agent.spec import SOLVERS
from data.instances import days_between

from .progress import Tracker, run_live
from .views import REQ_COLS, fmt, info_md, requests_rows, roster_html
from .ward import END, START, build_ward, observe, replan_suggestions, suggestions, type_of, ward_md

APP = P.build_graph(InMemorySaver())
DEFAULT = {"책임": 2, "일반": 6, "보조": 2}
AS_OF0 = "2027-02-08"
QUEUE_COLS = ["#", "보내는 사람", "요청"]
BOX_ADD = ("요청", "요청을 쓰고 Enter → 목록에 추가")
BOX_ANSWER = ("되묻기 답변", "답을 쓰고 Enter → 다시 해석")
CAND, NONE = "승인 대기 안", "없음"
FIRST_REPLAN = (date.fromisoformat(START) + timedelta(days=1)).isoformat()


def new_session(inst: dict | None, note: str = "") -> dict:
    if inst is not None:                         # own ID per session: interpretation memory is per instance
        inst = dict(inst, instance_id=f"demo_ward_{uuid.uuid4().hex[:8]}")
    return {"inst": inst, "note": note, "roster": None, "as_of": None, "pick": AS_OF0,
            "extras": [], "pending": [], "n": 0, "versions": [], "candidate": None,
            "thread": None, "waiting": None, "values": None, "compare": None,
            "tips": suggestions(inst) if inst else []}


def speakers(inst: dict | None) -> list[tuple[str, str]]:
    if not inst:
        return [("수간호사", "head_nurse")]
    return [("수간호사", "head_nurse")] + [(f"{n['name']} ({type_of(inst, n['nurse_id'])})", n["nurse_id"])
                                         for n in inst["nurses"]]


def who(inst: dict | None, speaker: str) -> str:
    if speaker == "head_nurse" or not inst:
        return "수간호사"
    return next((n["name"] for n in inst["nurses"] if n["nurse_id"] == speaker), speaker)


def _say(text: str) -> dict:
    return {"role": "assistant", "content": text}


def _md(d: str | None) -> str:
    return f"{int(d[5:7])}/{int(d[8:10])}" if d else "—"


# --------------------------------------------------------------------------- replan date
def _lowest(sess) -> str:
    """Earliest allowed replan date: never before the last replan, whose requests start there."""
    return max(FIRST_REPLAN, sess.get("as_of") or FIRST_REPLAN)


def _clean_date(value) -> str | None:
    try:
        return date.fromisoformat(str(value or "")[:10]).isoformat()
    except ValueError:
        return None


# --------------------------------------------------------------------------- roster versions
def _review(v: dict) -> dict:
    rv = v.get("review") or {}
    return {k: rv.get(k) for k in ("valid", "soft_total", "changes_from_base", "night_std", "weekend_std")}


def _names(sess) -> list[str]:
    return [x["name"] for x in sess["versions"]] + ([CAND] if sess.get("candidate") else [])


def _version(sess, name: str | None) -> dict | None:
    if name == CAND:
        return sess.get("candidate")
    return next((x for x in sess["versions"] if x["name"] == name), None)


def _default_view(sess) -> tuple[str | None, str]:
    """Show the newest roster (the one waiting for approval first), compared with the roster it started from."""
    names = _names(sess)
    if not names:
        return None, NONE
    shown = _version(sess, names[-1])
    return names[-1], shown.get("base") or NONE


def _roster_view(sess, view: str | None, base: str | None) -> str:
    shown, ref = _version(sess, view), _version(sess, base)
    if not shown:
        return roster_html(sess["inst"], None)
    return roster_html(sess["inst"], shown["roster"], ref["roster"] if ref else None, shown.get("as_of"))


def versions_md(sess) -> str:
    rows = [x for x in sess["versions"]] + ([sess["candidate"]] if sess.get("candidate") else [])
    if not rows:
        return "승인한 근무표가 버전으로 쌓입니다. 아래에서 볼 표와 비교 기준을 고르세요."
    lines = ["| 근무표 | 기준일 | 받은 요청 | 바뀐 칸 (출발한 표 대비) | soft 비용 | 나이트 편차 | 주말 편차 |",
             "|---|---|---|---|---|---|---|"]
    for x in rows:
        rv = x.get("review") or {}
        lines.append(f"| {x['name']} | {_md(x.get('as_of')) if x.get('as_of') else '—'} | {x['reqs']}건 | "
                     f"{fmt(rv.get('changes_from_base')) if x.get('base') else '—'} | {fmt(rv.get('soft_total'))} | "
                     f"{fmt(rv.get('night_std'))} | {fmt(rv.get('weekend_std'))} |")
    return ("\n".join(lines) + "\n\n<small>soft 비용은 그 시점까지 받은 요청 기준이라, 요청이 늘어난 재편성안이 "
            "더 높게 나올 수 있습니다.</small>")


# --------------------------------------------------------------------------- what the controls show
def queue_rows(sess) -> list[list]:
    return [[i, who(sess["inst"], p["speaker"]), p["text"]] for i, p in enumerate(sess["pending"], 1)]


def _stage1_count(sess) -> int:
    return sum(r["received_on"] == START for r in sess["extras"]) + len(sess["pending"])


def run_button(sess, busy: bool = False):
    waiting = (sess.get("waiting") or {}).get("type")
    if busy:
        return gr.update(value="실행 중…", interactive=False)
    if waiting == "approve":
        return gr.update(value="먼저 승인 또는 보류를 눌러 주세요", interactive=False)
    if waiting == "clarify":
        return gr.update(value="먼저 되묻기에 답해 주세요", interactive=False)
    if sess["roster"] is None:
        return gr.update(value=f"정규편성 실행 · 요청 {_stage1_count(sess)}건", interactive=bool(sess.get("inst")))
    n = len(sess["pending"])
    return gr.update(value=f"재편성 실행 · {_md(sess['pick'])}부터 · 새 요청 {n}건", interactive=n > 0)


def tips_update(sess):
    """Month-start suggestions until a roster is adopted, then mid-month ones for the chosen date."""
    if not sess.get("inst"):
        sess["tips"] = []
        return gr.update(choices=[], value=None)
    if sess["roster"] is None:
        sess["tips"], label = suggestions(sess["inst"]), "추천 요청 · 정규편성 (누르면 목록에 추가)"
    else:
        sess["tips"] = replan_suggestions(sess["inst"], sess["roster"], sess["pick"])
        label = f"추천 요청 · {_md(sess['pick'])} 재편성 (누르면 목록에 추가)"
    return gr.update(choices=[t[0] for t in sess["tips"]], value=None, label=label)


def box_update(sess, clear: bool = True):
    label, placeholder = BOX_ANSWER if (sess.get("waiting") or {}).get("type") == "clarify" else BOX_ADD
    return gr.update(label=label, placeholder=placeholder, **({"value": ""} if clear else {}))


def _outputs(sess, history, clear_box: bool = True, reset_pick: bool = False):
    waiting = (sess.get("waiting") or {}).get("type")
    info = info_md(sess.get("values")) or "아직 실행하지 않았습니다."
    view, base = _default_view(sess)
    names = _names(sess)
    pick = {"value": sess["pick"]} if reset_pick else {}
    return (history, sess, _roster_view(sess, view, base), info, requests_rows(sess.get("values")),
            box_update(sess, clear_box), gr.update(visible=waiting == "approve"),
            queue_rows(sess), run_button(sess),
            gr.update(visible=sess["roster"] is not None, interactive=sess["roster"] is not None, **pick),
            tips_update(sess), gr.update(choices=names, value=view),
            gr.update(choices=[NONE, *names], value=base), versions_md(sess))


def _live(sess, history):
    keep = gr.update()
    return (history, sess, keep, keep, keep, keep, gr.update(visible=False),
            queue_rows(sess), run_button(sess, busy=True), keep, keep, keep, keep, keep)


# --------------------------------------------------------------------------- running the agent
def _commit(sess, received_on: str) -> list[str]:
    """Move the queued requests into the ward's request log; return their new IDs."""
    ids = []
    for p in sess["pending"]:
        sess["n"] += 1
        rid = f"U{sess['n']:03d}"
        sess["extras"].append({
            "request_id": rid, "received_on": received_on, "text": p["text"],
            "speaker": {"role": "head_nurse"} if p["speaker"] == "head_nurse"
            else {"role": "nurse", "nurse_id": p["speaker"]}})
        ids.append(rid)
    sess["pending"] = []
    return ids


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
        sess["waiting"], sess["candidate"] = None, None
        yield _outputs(sess, history + [_say(f"오류: {type(e).__name__}: {str(e)[:300]}")])
        return
    history[slot] = tracker.message()
    snap = APP.get_state(config)
    v = snap.values
    sess["values"] = v
    waiting = next((t.interrupts[0].value for t in snap.tasks if t.interrupts), None)
    sess["waiting"] = waiting
    run = sess.get("run") or {}
    last = sess["versions"][-1]["name"] if sess["versions"] else None
    if v.get("problem") == "rerostering" and v.get("roster"):
        sess["compare"] = {k: v.get(k) for k in ("observation", "active", "records", "spec", "solver", "roster",
                                                  "review", "status")}
    if waiting and waiting["type"] == "clarify":
        qs = "\n".join(f"- [{rid}] {q}" for rid, q in waiting["questions"].items())
        text = f"확인이 필요합니다:\n{qs}\n\n아래 입력창에 답을 쓰면 이어서 해석합니다."
    elif waiting and waiting["type"] == "approve":
        sess["candidate"] = {"name": CAND, "roster": v.get("roster"), "as_of": run.get("as_of"), "base": last,
                             "review": _review(v), "reqs": len(sess["extras"])}
        text = waiting["message"] + "\n\n이 근무표를 채택할까요? 아래 **승인** 또는 **보류**를 누르세요."
        if last:
            text += f" 아래 **근무표** 탭에서 '{last}'에서 바뀐 칸을 빨간 테두리로 보여 줍니다."
    else:
        status = v.get("status") or "error"
        cand, sess["candidate"] = sess.get("candidate"), None
        if status in ("optimal", "feasible") and v.get("roster"):
            sess["roster"], sess["as_of"] = v["roster"], run.get("as_of")
            name = "정규편성" if not sess["versions"] else f"재편성 {len(sess['versions'])} ({_md(sess['as_of'])} 기준)"
            sess["versions"].append({"name": name, "roster": v["roster"], "as_of": sess["as_of"], "base": last,
                                     "review": (cand or {}).get("review") or _review(v), "reqs": len(sess["extras"])})
            sess["pick"] = max(sess["pick"], _lowest(sess))
            text = (f"승인했습니다. '{name}'으로 저장했습니다. 바꿀 요청을 목록에 모으고 기준일을 고른 뒤 "
                    "**재편성 실행**을 누르세요." if isinstance(inp, Command) else v.get("message", ""))
        else:
            text = v.get("message") or f"[{status}]"
            if sess["roster"] is not None and status != "infeasible":
                text += "\n\n(기존 근무표를 유지합니다.)"
    yield _outputs(sess, history + [_say(text)])


# --------------------------------------------------------------------------- handlers
def on_box(msg, history, sess, speaker):
    """Enter in the box: answer a pending question, otherwise queue the request."""
    msg = (msg or "").strip()
    if not msg or not sess.get("inst"):
        yield _outputs(sess, history, clear_box=False)
        return
    waiting = sess.get("waiting") or {}
    if waiting.get("type") == "clarify":
        history = history + [{"role": "user", "content": msg}]
        yield from _drive(sess, history, Command(resume={rid: msg for rid in waiting["questions"]}))
        return
    sess["pending"].append({"speaker": speaker or "head_nurse", "text": msg})
    yield _outputs(sess, history)


def on_run(history, sess, as_of, solver, tl, rag):
    """One optimization with every queued request: stage 1 before approval, a replan after."""
    if not sess.get("inst") or (sess.get("waiting") or {}).get("type"):
        yield _outputs(sess, history, clear_box=False)
        return
    os.environ["SOLVER"] = solver
    queued = [f"{i}. {who(sess['inst'], p['speaker'])}: {p['text']}" for i, p in enumerate(sess["pending"], 1)]
    if sess["roster"] is None:
        earlier = sum(r["received_on"] == START for r in sess["extras"])
        new_ids = _commit(sess, START)
        obs = observe(sess["inst"], sess["extras"], START, None, set(new_ids))
        head = f"**정규편성 실행** · 요청 {earlier + len(new_ids)}건" + (f" (앞서 보낸 {earlier}건 포함)" if earlier else "")
        sess["run"] = {"base": None, "as_of": None}
    else:
        day = _clean_date(as_of)
        if not day or not _lowest(sess) <= day <= END:
            gr.Warning(f"재편성 기준일은 {_md(_lowest(sess))}부터 {_md(END)} 사이로 골라 주세요.")
            yield _outputs(sess, history, clear_box=False)
            return
        if not sess["pending"]:
            gr.Warning("재편성할 새 요청을 먼저 목록에 추가해 주세요.")
            yield _outputs(sess, history, clear_box=False)
            return
        sess["pick"] = day
        new_ids = _commit(sess, day)
        obs = observe(sess["inst"], sess["extras"], day, sess["roster"], set(new_ids))
        head = f"**재편성 실행** · 기준일 {_md(day)} (이전 날짜 고정) · 새 요청 {len(new_ids)}건"
        sess["run"] = {"base": sess["roster"], "as_of": day}
    sess["thread"] = uuid.uuid4().hex
    history = history + [{"role": "user", "content": "\n".join([head, *queued]) if queued else head}]
    state = P.initial_state(obs, mode="demo", use_rag=bool(rag), max_retries=2, time_limit=float(tl),
                            keep_memory=True)
    yield from _drive(sess, history, state)


def on_as_of(value, sess):
    """A new replan date: keep it inside the allowed range and rebuild the mid-month suggestions."""
    if sess.get("roster") is None:
        return sess, gr.update(), gr.update(), gr.update()
    day, low = _clean_date(value), _lowest(sess)
    fixed = None
    if not day or not low <= day <= END:
        fixed = low if not day or day < low else END
        gr.Warning(f"재편성 기준일은 {_md(low)}부터 {_md(END)} 사이입니다. {_md(fixed)}로 맞췄습니다.")
    sess["pick"] = fixed or day
    return (sess, gr.update(value=fixed) if fixed else gr.update(), tips_update(sess), run_button(sess))


def on_decide(decision: bool):
    def handler(history, sess):
        if (sess.get("waiting") or {}).get("type") != "approve":
            yield _outputs(sess, history, clear_box=False)
            return
        history = history + [{"role": "user", "content": "승인" if decision else "보류"}]
        yield from _drive(sess, history, Command(resume=decision))
    return handler


def on_pop(sess):
    if sess["pending"]:
        sess["pending"].pop()
    return sess, queue_rows(sess), run_button(sess)


def on_clear(sess):
    sess["pending"] = []
    return sess, queue_rows(sess), run_button(sess)


def on_view(view, base, sess):
    return _roster_view(sess, view, base)


def _fresh(sess):
    P._SESSIONS.pop((sess.get("inst") or {}).get("instance_id"), None)
    return (*_outputs(sess, [], reset_pick=True),
            ward_md(sess["inst"], sess["note"]) if sess["inst"] else f"⚠️ {sess['note']}",
            gr.update(choices=speakers(sess["inst"]), value="head_nurse"))


def on_build(head, regular, aide, sess):
    inst, note = build_ward({"책임": head, "일반": regular, "보조": aide})
    if inst is None:
        gr.Warning(note)
        return (*(gr.update() for _ in range(14)), f"⚠️ {note}", gr.update())
    P._SESSIONS.pop((sess.get("inst") or {}).get("instance_id"), None)
    return _fresh(new_session(inst, note))


def on_reset(sess):
    return _fresh(new_session(sess["inst"], sess["note"]))


def on_tip(label, sess):
    """A suggested request goes straight into the list."""
    hit = next((t for t in sess.get("tips") or [] if t[0] == label), None)
    if hit and sess.get("inst"):
        sess["pending"].append({"speaker": hit[1], "text": hit[2]})
    return sess, queue_rows(sess), run_button(sess), gr.update(value=None)


# --------------------------------------------------------------------------- layout
def build() -> None:
    """Top: ward line. Middle: requests (left) and conversation (right). Bottom: results as tabs."""
    from .compare import panel

    inst0, note0 = build_ward(DEFAULT)
    sess0 = new_session(inst0, note0)
    sess = gr.State(sess0)
    with gr.Group(elem_classes="ward-box"):
        with gr.Row(equal_height=False):
            with gr.Column(scale=4, min_width=360):
                ward = gr.Markdown(ward_md(inst0, note0), elem_classes="summary-md")
            with gr.Row(elem_classes="ward-edit"):
                head = gr.Number(value=DEFAULT["책임"], precision=0, minimum=0, maximum=6, label="책임",
                                 min_width=0, elem_classes="ward-num")
                regular = gr.Number(value=DEFAULT["일반"], precision=0, minimum=0, maximum=16, label="일반",
                                    min_width=0, elem_classes="ward-num")
                aide = gr.Number(value=DEFAULT["보조"], precision=0, minimum=0, maximum=6, label="보조",
                                 min_width=0, elem_classes="ward-num")
                make = gr.Button("병동 다시 만들기", size="sm", min_width=0, elem_classes="ward-make")
    with gr.Row(equal_height=False):
        # left: what will be run - suggestions and the queued requests
        with gr.Column(scale=2):
            with gr.Group():
                tips = gr.Radio([t[0] for t in sess0["tips"]], value=None,
                                label="추천 요청 · 정규편성 (누르면 목록에 추가)", elem_classes="tips")
                queue = gr.Dataframe(headers=QUEUE_COLS, value=[], label="실행할 요청", wrap=True,
                                     interactive=False, column_widths=["8%", "20%", "72%"], max_height=300)
                with gr.Row():
                    pop = gr.Button("마지막 요청 빼기", size="sm")
                    clear = gr.Button("목록 비우기", size="sm")
            with gr.Group():
                with gr.Row(equal_height=True):
                    solver = gr.Dropdown(list(SOLVERS), value=P.default_solver(), label="기본 솔버", min_width=110)
                    tl = gr.Number(value=15, precision=0, minimum=5, label="솔버 시간(초)", min_width=110)
                    rag = gr.Checkbox(value=True, label="지식 검색 (RAG)", min_width=110)
            reset = gr.Button("처음부터 다시 (병동 유지)", size="sm")
        # right: the conversation, with the input bar under it as in a chat app
        with gr.Column(scale=3):
            chat = gr.Chatbot(height=400, label="대화",
                              placeholder="아래 입력창에 요청을 쓰거나 왼쪽 추천 요청을 눌러 목록에 모은 뒤, "
                                          "맨 아래 버튼으로 정규편성을 실행하세요. 정규편성을 승인하면 재편성 기준일을 "
                                          "골라 그날부터 다시 짤 수 있습니다.")
            with gr.Row(visible=False) as approve_row:
                yes = gr.Button("승인", variant="primary")
                no = gr.Button("보류")
            with gr.Group(elem_classes="prompt-bar"):
                with gr.Row(equal_height=False):
                    speaker = gr.Dropdown(speakers(inst0), value="head_nurse", label="보내는 사람", show_label=False,
                                          container=False,
                                          scale=0, min_width=130, elem_classes="speaker")
                    box = gr.Textbox(label=BOX_ADD[0], placeholder=BOX_ADD[1], show_label=False, container=False,
                                     lines=1, scale=5, autofocus=True, elem_classes="prompt")
                    send = gr.Button("보내기", scale=0, min_width=80, elem_classes="send")
            with gr.Row(equal_height=True):
                as_of = gr.DateTime(value=AS_OF0, include_time=False, type="string", label="재편성 기준일 (이전 날짜는 고정)",
                                    interactive=False, visible=False, scale=1, min_width=220, elem_classes="asof")
                run = gr.Button("정규편성 실행 · 요청 0건", variant="primary", scale=2)
    with gr.Tabs():
        with gr.Tab("근무표"):
            versions = gr.Markdown(versions_md(sess0))
            with gr.Row():
                view = gr.Radio([], value=None, label="볼 근무표")
                base = gr.Radio([NONE], value=NONE, label="비교 기준 (바뀐 칸을 빨간 테두리로)")
            roster = gr.HTML(roster_html(inst0, None))
        with gr.Tab("해석된 요청"):
            reqs = gr.Dataframe(headers=REQ_COLS, value=[], wrap=True, max_height=420)
        with gr.Tab("실행 정보"):
            info = gr.Markdown("아직 실행하지 않았습니다.")
        with gr.Tab("변경 상한 비교"):
            panel(sess, tl, roster_html, accordion=False)
    outs = [chat, sess, roster, info, reqs, box, approve_row, queue, run, as_of, tips, view, base, versions]
    fresh_outs = [*outs, ward, speaker]
    box.submit(on_box, [box, chat, sess, speaker], outs)
    send.click(on_box, [box, chat, sess, speaker], outs)
    run.click(on_run, [chat, sess, as_of, solver, tl, rag], outs)
    yes.click(on_decide(True), [chat, sess], outs)
    no.click(on_decide(False), [chat, sess], outs)
    pop.click(on_pop, [sess], [sess, queue, run])
    clear.click(on_clear, [sess], [sess, queue, run])
    make.click(on_build, [head, regular, aide, sess], fresh_outs)
    reset.click(on_reset, [sess], fresh_outs)
    tips.input(on_tip, [tips, sess], [sess, queue, run, tips])
    as_of.change(on_as_of, [as_of, sess], [sess, as_of, tips, run])
    view.input(on_view, [view, base, sess], roster)
    base.input(on_view, [view, base, sess], roster)
