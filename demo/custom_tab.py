"""Free-typing tab: build a small ward, collect requests in a list, then plan or replan once.

Requests typed here are only queued; nothing is solved until the run button is pressed, so
several requests go into one optimization. Runs the pipeline in demo mode: the agent asks the
head nurse when a request is unclear, and a roster is adopted only after approval. After
approval, the next run replans from the chosen date with the queued requests; earlier days
stay frozen. Every adopted roster is kept as a version, so any two can be compared cell by cell.
"""
from __future__ import annotations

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
from .winter import market_enabled

APP = P.build_graph(InMemorySaver())
DEFAULT = {"책임": 2, "일반": 6, "보조": 2}
AS_OF0 = "2027-02-08"
QUEUE_COLS = ["#", "보내는 사람", "요청"]
ASK_HINT = "요청을 쓰고 Enter → 목록에 추가"
REPLY_HINT = ("현재 질문에 답하고 Enter", "되묻기 질문이 오면 여기에 답합니다")
CAND, NONE = "승인 대기 안", "없음"
FIRST_REPLAN = (date.fromisoformat(START) + timedelta(days=1)).isoformat()


def new_session(inst: dict | None, note: str = "") -> dict:
    if inst is not None:
        inst = dict(inst, instance_id=f"demo_ward_{uuid.uuid4().hex[:8]}")
    return {"inst": inst, "note": note, "roster": None, "as_of": None, "pick": AS_OF0,
            "extras": [], "pending": [], "n": 0, "versions": [], "candidate": None,
            "thread": None, "waiting": None, "values": None, "compare": None, "memory": {}, "answers": {},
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
def _request_text(request: dict) -> str:
    answers = [qa["answer"] for qa in request.get("clarifications", [])]
    return request["text"] + (" · 이전 답변 " + " → ".join(answers) if answers else "")


def queue_rows(sess) -> list[list]:
    return [[i, who(sess["inst"], p["speaker"]), _request_text(p)] for i, p in enumerate(sess["pending"], 1)]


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


def ask_update(clear: bool):
    """The request box (left): always for queueing requests."""
    return gr.update(interactive=True, **({"value": ""} if clear else {}))


def reply_updates(sess, clear: bool):
    """The answer box under the chat and its button: on only while a question waits."""
    on = (sess.get("waiting") or {}).get("type") == "clarify"
    return (gr.update(interactive=on, placeholder=REPLY_HINT[0] if on else REPLY_HINT[1],
                      **({"value": ""} if clear else {})),
            gr.update(interactive=on))


def _outputs(sess, history, clear_box: bool | str = "reply", reset_pick: bool = False):
    """clear_box: "ask" or "reply" empties that input, True both, False neither."""
    waiting = (sess.get("waiting") or {}).get("type")
    info = info_md(sess.get("values")) or "아직 실행하지 않았습니다."
    view, base = _default_view(sess)
    names = _names(sess)
    pick = {"value": sess["pick"]} if reset_pick else {}
    return (history, sess, _roster_view(sess, view, base), info, requests_rows(sess.get("values")),
            ask_update(clear_box in (True, "ask")), *reply_updates(sess, clear_box in (True, "reply")),
            gr.update(visible=waiting == "approve"),
            queue_rows(sess), run_button(sess),
            gr.update(visible=sess["roster"] is not None, interactive=sess["roster"] is not None, **pick),
            tips_update(sess), gr.update(choices=names, value=view),
            gr.update(choices=[NONE, *names], value=base), versions_md(sess))


def _live(sess, history):
    keep = gr.update()
    off = gr.update(interactive=False)
    return (history, sess, keep, keep, keep, off, off, off, gr.update(visible=False),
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
            "clarifications": p.get("clarifications", []),
            "speaker": {"role": "head_nurse"} if p["speaker"] == "head_nurse"
            else {"role": "nurse", "nurse_id": p["speaker"]}})
        ids.append(rid)
    sess["pending"] = []
    return ids


def _restore_queue(sess):
    """Return a failed batch to the editable queue, retaining any answers."""
    ids = set(sess["run"]["ids"])
    restored = []
    for raw in sess["extras"]:
        if raw["request_id"] in ids:
            restored.append({"speaker": raw["speaker"].get("nurse_id", "head_nurse"), "text": raw["text"],
                             "clarifications": raw.get("clarifications", [])})
    sess["extras"] = [r for r in sess["extras"] if r["request_id"] not in ids]
    sess["pending"] = restored + sess["pending"]
    return "\n\n이번 요청을 목록으로 돌려놓았습니다. 내용을 확인한 뒤 다시 실행해 주세요." if restored else ""


def _question(sess):
    questions = sess["waiting"]["questions"]
    rid = next(k for k in questions if k not in sess["answers"])
    raw = next(r for r in sess["extras"] if r["request_id"] == rid)
    name = who(sess["inst"], raw["speaker"].get("nurse_id", "head_nurse"))
    return (f"**확인 {len(sess['answers']) + 1}/{len(questions)}** · {rid} · {name}\n\n"
            f"“{_request_text(raw)}”\n\n{questions[rid]}\n\n대화 아래 답변 칸에 이 요청의 답만 적어 주세요.")


def _drive(sess, history, inp):
    """Run the graph with a live step timeline in the chat; then read where it stopped."""
    thread = sess["thread"]
    config = {"configurable": {"thread_id": thread}, "recursion_limit": 60}
    tracker = Tracker()
    history = history + [tracker.message()]
    slot = len(history) - 1
    sess["busy"] = True
    try:
        for _ in run_live(APP, inp, config, tracker):
            history[slot] = tracker.message()
            yield _live(sess, history)
        snap = APP.get_state(config)
    except Exception as e:  # noqa: BLE001 - show the error, keep the session
        history[slot] = tracker.message()
        sess["waiting"], sess["candidate"] = None, None
        APP.checkpointer.delete_thread(thread)
        text = f"오류: {type(e).__name__}: {str(e)[:300]}" + _restore_queue(sess)
        yield _outputs(sess, history + [_say(text)])
        return
    finally:
        sess["busy"] = False
    history[slot] = tracker.message()
    v = snap.values
    sess["values"] = v
    waiting = next((t.interrupts[0].value for t in snap.tasks if t.interrupts), None)
    sess["waiting"] = waiting
    sess["answers"] = {}
    if not waiting:
        APP.checkpointer.delete_thread(thread)
    by_id = {r["request_id"]: r for r in v["observation"]["requests"]}
    sess["extras"] = [by_id.get(r["request_id"], r) for r in sess["extras"]]
    run = sess.get("run") or {}
    last = sess["versions"][-1]["name"] if sess["versions"] else None
    if v.get("problem") == "rerostering" and v.get("roster"):
        sess["compare"] = {k: v.get(k) for k in ("observation", "active", "records", "spec", "solver", "roster",
                                                  "review", "status")}
    if waiting and waiting["type"] == "clarify":
        text = _question(sess)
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
            sess["memory"] = v["memory"]
            sess["roster"], sess["as_of"] = v["roster"], run.get("as_of")
            name = "정규편성" if not sess["versions"] else f"재편성 {len(sess['versions'])} ({_md(sess['as_of'])} 기준)"
            sess["versions"].append({"name": name, "roster": v["roster"], "as_of": sess["as_of"], "base": last,
                                     "review": (cand or {}).get("review") or _review(v), "reqs": len(sess["extras"])})
            sess["pick"] = max(sess["pick"], _lowest(sess))
            text = (f"승인했습니다. '{name}'으로 저장했습니다. 바꿀 요청을 목록에 모으고 기준일을 고른 뒤 "
                    "**재편성 실행**을 누르세요." if isinstance(inp, Command) else v.get("message", ""))
        else:
            text = v.get("message") or f"[{status}]"
            text += _restore_queue(sess)
            if sess["roster"] is not None and status != "infeasible":
                text += "\n\n(기존 근무표를 유지합니다.)"
    yield _outputs(sess, history + [_say(text)])


# --------------------------------------------------------------------------- handlers
def on_ask(msg, history, sess, speaker):
    """Enter in the request box (left): queue the request for the next run."""
    if sess.get("busy"):
        yield gr.skip()
        return
    msg = (msg or "").strip()
    if not msg or not sess.get("inst"):
        yield _outputs(sess, history, clear_box=False)
        return
    sess["pending"].append({"speaker": speaker or "head_nurse", "text": msg})
    yield _outputs(sess, history, clear_box="ask")


def on_reply(msg, history, sess):
    """Enter in the answer box (under the chat): answer the current question; resume when all are answered."""
    if sess.get("busy"):
        yield gr.skip()
        return
    msg = (msg or "").strip()
    waiting = sess.get("waiting") or {}
    if not msg or waiting.get("type") != "clarify":
        yield _outputs(sess, history, clear_box=False)
        return
    rid = next(k for k in waiting["questions"] if k not in sess["answers"])
    sess["answers"][rid] = msg
    history = history + [{"role": "user", "content": f"{rid} · {msg}"}]
    if len(sess["answers"]) < len(waiting["questions"]):
        yield _outputs(sess, history + [_say(_question(sess))])
        return
    yield from _drive(sess, history, Command(resume=dict(sess["answers"])))


def on_run(history, sess, as_of, solver, tl, rag):
    """One optimization with every queued request: stage 1 before approval, a replan after."""
    if sess.get("busy"):
        yield gr.skip()
        return
    if not sess.get("inst") or (sess.get("waiting") or {}).get("type"):
        yield _outputs(sess, history, clear_box=False)
        return
    if tl is None or tl <= 0:
        gr.Warning("솔버 시간을 입력해 주세요.")
        yield _outputs(sess, history, clear_box=False)
        return
    queued = [f"{i}. {who(sess['inst'], p['speaker'])}: {_request_text(p)}" for i, p in enumerate(sess["pending"], 1)]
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
    sess["run"]["ids"] = new_ids
    sess["thread"] = uuid.uuid4().hex
    history = history + [{"role": "user", "content": "\n".join([head, *queued]) if queued else head}]
    state = P.initial_state(obs, mode="demo", use_rag=bool(rag), max_retries=2, time_limit=float(tl),
                            memory=sess["memory"], solver=solver)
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
        if sess.get("busy"):
            yield gr.skip()
            return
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
    return (*_outputs(sess, [], clear_box=True, reset_pick=True),
            ward_md(sess["inst"], sess["note"]) if sess["inst"] else f"⚠️ {sess['note']}",
            gr.update(choices=speakers(sess["inst"]), value="head_nurse"))


def _discard_thread(sess):
    if sess.get("thread"):
        APP.checkpointer.delete_thread(sess["thread"])


def on_build(head, regular, aide, sess):
    if sess.get("busy"):
        gr.Warning("실행이 끝난 뒤 병동을 다시 만들어 주세요.")
        return gr.skip()
    inst, note = build_ward({"책임": head, "일반": regular, "보조": aide})
    if inst is None:
        gr.Warning(note)
        return (*(gr.update() for _ in range(16)), f"⚠️ {note}", gr.update())
    _discard_thread(sess)
    return _fresh(new_session(inst, note))


def on_reset(sess):
    if sess.get("busy"):
        gr.Warning("실행이 끝난 뒤 초기화해 주세요.")
        return gr.skip()
    _discard_thread(sess)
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
    sess = gr.State(sess0, delete_callback=_discard_thread)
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
        with gr.Column(scale=1, min_width=400):
            with gr.Group():
                tips = gr.Radio([t[0] for t in sess0["tips"]], value=None,
                                label="추천 요청 · 정규편성 (누르면 목록에 추가)", elem_classes="tips")
            with gr.Group(elem_classes="prompt-bar"):
                with gr.Row(equal_height=False):
                    speaker = gr.Dropdown(speakers(inst0), value="head_nurse", label="보내는 사람", show_label=False,
                                          container=False, scale=0, min_width=130, elem_classes="speaker")
                    ask = gr.Textbox(label="요청 직접 쓰기", placeholder=ASK_HINT, show_label=False, container=False,
                                     lines=1, scale=5, autofocus=not market_enabled(), elem_classes="prompt")
                    add = gr.Button("목록에 추가", scale=0, min_width=108, elem_classes="send")
            with gr.Group():
                queue = gr.Dataframe(headers=QUEUE_COLS, value=[], label="실행할 요청", wrap=True,
                                     elem_classes="request-queue",
                                     interactive=False, column_widths=["6%", "16%", "78%"], max_height=300)
                with gr.Row():
                    pop = gr.Button("마지막 요청 빼기", size="sm")
                    clear = gr.Button("목록 비우기", size="sm")
            with gr.Group(elem_classes="solver-settings"):
                with gr.Row(equal_height=True):
                    solver = gr.Dropdown(list(SOLVERS), value=P.default_solver(), label="기본 솔버", min_width=110)
                    tl = gr.Number(value=30, precision=0, minimum=5, label="솔버 시간(초)", min_width=110)
                    rag = gr.Checkbox(value=True, label="지식 검색 (RAG)", min_width=110)
            reset = gr.Button("처음부터 다시 (병동 유지)", size="sm")
        # right: the conversation; its own box only answers the agent's questions
        with gr.Column(scale=1, min_width=400):
            chat = gr.Chatbot(
                height=400, label="대화", elem_classes="schedule-chat",
                placeholder=(
                    "- **추천 요청**을 고르거나 직접 입력해 목록에 추가하세요.\n"
                    "- 목록을 확인하고 **정규편성 실행**을 누르세요.\n"
                    "- 에이전트가 되물으면 아래 **답변** 칸에 입력하세요.\n"
                    "- 승인 후에는 **재편성 기준일**부터 다시 편성할 수 있어요."
                ),
            )
            with gr.Row(visible=False) as approve_row:
                yes = gr.Button("승인", variant="primary")
                no = gr.Button("보류")
            with gr.Group(elem_classes=["prompt-bar", "reply-bar"]):
                with gr.Row(equal_height=False):
                    reply = gr.Textbox(label="되묻기 답변", placeholder=REPLY_HINT[1], show_label=False,
                                       container=False, lines=1, scale=5, interactive=False, elem_classes="prompt")
                    answer = gr.Button("답변", scale=0, min_width=80, interactive=False, elem_classes="send")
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
    outs = [chat, sess, roster, info, reqs, ask, reply, answer, approve_row, queue, run, as_of, tips, view, base,
            versions]
    fresh_outs = [*outs, ward, speaker]
    ask.submit(on_ask, [ask, chat, sess, speaker], outs)
    add.click(on_ask, [ask, chat, sess, speaker], outs)
    reply.submit(on_reply, [reply, chat, sess], outs)
    answer.click(on_reply, [reply, chat, sess], outs)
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
