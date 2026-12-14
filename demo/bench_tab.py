"""Benchmark tab: run one data-set case stage by stage, scored the way bench/run_bench.py scores it.

Stage 1 plans the month from the month-start requests; stage 2 (enabled once stage 1 has a
roster) replans from the event date with the stage-1 roster frozen before it. Runs in bench
mode (no questions, no approval). Inputs, gold interpretations and the agent's
interpretations are listed side by side; the Oracle comes from saved results (results.py).
"""
from __future__ import annotations

import time
import uuid
from datetime import date

import gradio as gr
from langgraph.checkpoint.memory import InMemorySaver

from agent import pipeline as P
from bench.evaluator import _canonical_req_tuple, evaluate_parsed_requests, evaluate_roster
from data import generate_scenario, get_observation, load_expectations, load_instance, load_scenario

from .progress import Tracker, run_live
from .results import stored
from .views import fmt, record_text, roster_html, speaker_text

APP = P.build_graph(InMemorySaver())     # bench mode never pauses; the checkpointer keeps the final state
INSTANCES = ["inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"]
SCENARIOS = ["single_sick", "advance_notice", "compound_disruption", "infeasible_shortage"]
SEEDS = [0, 1, 42]                        # the seeds the data set lists (data/combinations.csv)
STAGES = {1: "1_initial", 2: "2_reroster"}
IN_COLS = ["요청", "보낸 사람", "받은 날", "문장", "정답 해석", "에이전트 해석", "일치"]
WEEK = "월화수목금토일"


def case_of(iid: str, scenario: str, seed) -> dict:
    case = generate_scenario(iid, scenario, int(seed))
    gold = load_expectations(case)
    event_date = case["events"][0]["announced_on"] if case["events"] else None
    upto = list(gold["initial_requests"])
    for e in case["events"]:
        if event_date and e["announced_on"] <= event_date:
            upto += gold["events"][e["event_id"]]["requests"]
    return {"iid": iid, "scenario": scenario, "seed": int(seed), "case": case, "gold": gold,
            "event_date": event_date, "expected": {1: gold["initial_requests"], 2: upto}}


def new_session(iid: str, scenario: str, seed) -> dict:
    return {"key": (iid, scenario, int(seed)), 1: None, 2: None}


def _md_date(d: str | None) -> str:
    if not d:
        return "—"
    dd = date.fromisoformat(d)
    return f"{dd.month}/{dd.day}({WEEK[dd.weekday()]})"


def case_md(c: dict) -> str:
    inst = load_instance(c["iid"])
    events = c["case"]["events"]
    who = ", ".join(sorted({speaker_text(inst, e["message"]["speaker"]) for e in events}))
    stage2 = (f"2단계 {_md_date(c['event_date'])} 사건 {len(events)}건 ({who})" if events else "2단계 없음")
    return (f"**시나리오: {c['scenario']}** · {load_scenario(c['scenario'])['description']}\n\n"
            f"<small>1단계 {_md_date(inst['start_date'])} 정규편성 요청 {len(inst['initial_requests'])}건 → {stage2}"
            f" · 시드는 2단계 사건의 날짜와 대상만 바꿉니다</small>")


def input_rows(c: dict, stage: int, parsed: list | None) -> list[list]:
    inst = load_instance(c["iid"])
    if stage == 1:
        raws, golds = inst["initial_requests"], c["gold"]["initial_requests"]
    else:
        raws = [e["message"] for e in c["case"]["events"] if e["announced_on"] <= (c["event_date"] or "")]
        golds = [r for e in c["case"]["events"] for r in c["gold"]["events"][e["event_id"]]["requests"]]
    gold = {r["request_id"]: r for r in golds}
    got = {r["request_id"]: r for r in parsed or [] if isinstance(r, dict) and r.get("request_id")}
    rows = []
    for raw in raws:
        rid = raw["request_id"]
        g, a = gold.get(rid), got.get(rid)
        if parsed is None:
            mark = ""
        elif not g or g.get("kind") == "planning_instruction":
            mark = "채점 제외"
        elif a is None:
            mark = "✗ 없음"
        else:
            mark = "✓" if _canonical_req_tuple(g) == _canonical_req_tuple(a) else "✗"
        rows.append([rid, speaker_text(inst, raw.get("speaker")), _md_date(raw.get("received_on")), raw["text"],
                     record_text(g), record_text(a) if parsed is not None else "—", mark])
    return rows


def _pct(x):
    return "—" if x is None else f"{x:+.2f}%"


def _ok(valid, errors) -> str:
    if valid is None:
        return "—"
    return "✅" if valid else ("❌ " + (f"{int(errors)}건" if errors else ""))


def _stage_cells(c: dict, stage: int, run: dict | None) -> tuple[dict, list[str]]:
    """Cells 'agent / oracle' per criterion for one stage, and the notes for under the table."""
    if stage == 2 and c["event_date"] is None:
        return {}, []
    o = stored("oracle", c["iid"], c["scenario"], c["seed"], STAGES[stage]) or {}
    pair = lambda a, b: f"{a} / {b}"  # noqa: E731
    if run is None:
        res = ev = parse = None
    else:
        res, ev, parse = run["res"], run["ev"], run["parse"]
    rate = (parse or {}).get("exact_match_rate")
    cells = {
        "상태": pair(res.status if res else "—", o.get("status") or "—"),
        "유효성": pair(_ok((ev or {}).get("valid"), (ev or {}).get("hard_error_count")) if ev else "—",
                    _ok(o.get("valid"), o.get("hard_errors")) if o else "—"),
        "soft 비용 ↓": pair(fmt((ev or {}).get("soft_total")), fmt(o.get("soft_total"))),
        "Oracle 대비 격차": _pct((ev or {}).get("optimality_gap_pct")),
        "바뀐 칸": pair(fmt((ev or {}).get("changes_from_base")), fmt(o.get("changes"))) if stage == 2 else "—",
        "나이트 편차": pair(fmt((ev or {}).get("night_std")), fmt(o.get("night_std"))),
        "주말 편차": pair(fmt((ev or {}).get("weekend_std")), fmt(o.get("weekend_std"))),
        "나이트 횟수 차 (최다−최소) ↓": pair(fmt((ev or {}).get("night_spread")), fmt(o.get("night_spread"))),
        "최대 연속 나이트 ↓": pair(fmt((ev or {}).get("max_consec_night")), fmt(o.get("max_consec_night"))),
        "나이트→휴무 1일→얼리·데이 ↓": pair(fmt((ev or {}).get("n_1off_ed_count")), fmt(o.get("n_1off_ed_count"))),
        "하루짜리 휴무 ↓": pair(fmt((ev or {}).get("one_day_off_count")), fmt(o.get("one_day_off_count"))),
        "해석 정확도": f"{parse['exact_matches']}/{parse['expected_count']} ({rate:.0%})" if rate is not None else "—",
        "시간": pair(f"{res.elapsed_sec:.0f}초" if res else "—", f"{o['elapsed_sec']:.0f}초" if o.get("elapsed_sec") else "—"),
        "재시도 · 토큰": f"{res.retry_count}회 · {res.prompt_tokens + res.completion_tokens:,}" if res else "—",
    }
    notes = []
    if ev and (ev.get("optimality_gap_pct") or 0) < 0:
        notes.append(f"{stage}단계 격차가 음수: 저장된 Oracle도 시간 제한 안에서 찾은 해라 에이전트가 더 낮을 수 있습니다.")
    if ev and ev.get("hard_errors"):
        notes.append(f"{stage}단계 필수 위반 예: {ev['hard_errors'][:3]}")
    if parse and parse.get("missing_ids"):
        notes.append(f"{stage}단계에서 정답과 다른 요청: {', '.join(parse['missing_ids'][:10])}")
    if o.get("source"):
        notes.append(f"Oracle: {o['source']}")
    elif not o:
        notes.append(f"{stage}단계: 저장된 Oracle 결과가 없어 격차를 계산하지 않았습니다.")
    return cells, notes


def summary_md(c: dict, sess: dict) -> str:
    one, n1 = _stage_cells(c, 1, sess.get(1))
    two, n2 = _stage_cells(c, 2, sess.get(2))
    head2 = f"2단계 재편성 · {_md_date(c['event_date'])}" if c["event_date"] else "2단계 · 사건 없음"
    lines = ["<small>칸 = 에이전트 (이번 실행) / Oracle (저장된 결과) · ↓ 낮을수록 좋음</small>", "",
             f"| 기준 | 1단계 정규편성 · {_md_date(load_instance(c['iid'])['start_date'])} | {head2} |", "|---|---|---|"]
    lines += [f"| {k} | {one.get(k, '—')} | {two.get(k, '—')} |" for k in one]
    notes = list(dict.fromkeys(n1 + n2))       # one source line when both stages share the file
    return "\n".join(lines) + ("\n\n<small>" + "<br>".join(notes) + "</small>" if notes else "")


# --------------------------------------------------------------------------- handlers
def _view(c, sess, stage_view):
    stage = 2 if str(stage_view).startswith("2") else 1
    run = sess.get(stage)
    return input_rows(c, stage, run["res"].parsed_requests if run else None)


def _roster(c, sess):
    run = sess.get(2) or sess.get(1)
    if not run or not run["res"].roster:
        return roster_html(None, None)
    inst = load_instance(c["iid"])
    if sess.get(2) and sess[2]["res"].roster:
        return roster_html(inst, sess[2]["res"].roster, sess[1]["res"].roster, c["event_date"])
    return roster_html(inst, sess[1]["res"].roster)


def _buttons(c, sess, busy=False):
    ready2 = bool(sess.get(1) and sess[1]["res"].roster and c["event_date"])
    return gr.update(interactive=not busy), gr.update(interactive=ready2 and not busy)


def on_case(iid, scenario, seed):
    c = case_of(iid, scenario, seed)
    sess = new_session(iid, scenario, seed)
    return (case_md(c), sess, [], summary_md(c, sess), gr.update(value="1단계 입력"), input_rows(c, 1, None),
            roster_html(None, None), *_buttons(c, sess))


def run_stage(stage: int):
    def handler(history, sess, iid, scenario, seed, tl, rag):
        c = case_of(iid, scenario, seed)
        if sess.get("key") != (iid, scenario, int(seed)):
            sess = new_session(iid, scenario, seed)
        inst = load_instance(iid)
        if stage == 1:
            sess[2] = None
            obs = get_observation(c["case"], inst["start_date"])
            prev, as_of = None, None
            label = f"(1단계 실행 · 정규편성 요청 {len(obs['requests'])}건)"
        else:
            base = (sess.get(1) or {}).get("res")
            if not base or not base.roster or not c["event_date"]:
                yield (history, sess, gr.update(), gr.update(), gr.update(), gr.update(), *_buttons(c, sess))
                return
            prev, as_of = base.roster, c["event_date"]
            obs = get_observation(c["case"], as_of, prev)
            label = f"(2단계 실행 · {_md_date(as_of)} 사건 {len(obs['new_events'])}건, 이전 요청 해석은 재사용)"
        state = P.initial_state(obs, mode="bench", use_rag=bool(rag), max_retries=2, time_limit=float(tl),
                                memory=sess[1]["memory"] if stage == 2 else {})
        config = {"configurable": {"thread_id": uuid.uuid4().hex}, "recursion_limit": 60}
        tracker = Tracker()
        history = history + [{"role": "user", "content": label}, tracker.message()]
        slot = len(history) - 1
        t0 = time.perf_counter()
        try:
            for _ in run_live(APP, state, config, tracker):
                history[slot] = tracker.message()
                yield (history, sess, gr.update(), gr.update(), gr.update(), gr.update(), *_buttons(c, sess, busy=True))
            final = APP.get_state(config).values
        except Exception as e:  # noqa: BLE001 - scored like the benchmark: an error is a failed stage
            final = dict(state, status="error", message=f"{type(e).__name__}: {e}"[:500])
        finally:
            APP.checkpointer.delete_thread(config["configurable"]["thread_id"])
        history[slot] = tracker.message()
        res = P.to_result(final, time.perf_counter() - t0)
        o = stored("oracle", iid, scenario, seed, STAGES[stage])
        ev = evaluate_roster(res.roster, inst, previous_roster=prev, as_of=as_of,
                             expected_requests=c["expected"][stage],
                             oracle_obj=(o or {}).get("soft_total"))
        parse = evaluate_parsed_requests(res.parsed_requests, c["expected"][stage])
        sess[stage] = {"res": res, "ev": ev, "parse": parse, "memory": final["memory"]}
        rate = parse.get("exact_match_rate")
        text = (f"**{stage}단계 결과** `{res.status}` · " + ("유효" if ev.get("valid") else "무효/근무표 없음")
                + f" · soft {fmt(ev.get('soft_total'))}"
                + (f" · Oracle 대비 {_pct(ev.get('optimality_gap_pct'))}" if ev.get("optimality_gap_pct") is not None else "")
                + (f" · 해석 정확도 {rate:.0%}" if rate is not None else "")
                + (f"\n\n{final.get('message')}" if final.get("message") else ""))
        if stage == 1 and res.roster and c["event_date"]:
            text += "\n\n이제 **2단계 실행**을 누를 수 있습니다."
        history = history + [{"role": "assistant", "content": text}]
        view = f"{stage}단계 입력"
        yield (history, sess, summary_md(c, sess), gr.update(value=view), input_rows(c, stage, res.parsed_requests),
               _roster(c, sess), *_buttons(c, sess))
    return handler


def on_view(stage_view, sess, iid, scenario, seed):
    return _view(case_of(iid, scenario, seed), sess, stage_view)


# --------------------------------------------------------------------------- layout
def build() -> None:
    """Top: case and stage buttons. Middle: progress (left) and scores (right). Bottom: tabs."""
    c0 = case_of(INSTANCES[0], "compound_disruption", 42)
    sess = gr.State(new_session(INSTANCES[0], "compound_disruption", 42))
    with gr.Row(equal_height=False):
        iid = gr.Dropdown(INSTANCES, value=INSTANCES[0], label="병동", scale=1, min_width=170)
        scenario = gr.Dropdown([(f"{s}: {load_scenario(s)['description']}", s) for s in SCENARIOS],
                               value="compound_disruption", label="시나리오", scale=3, min_width=240)
        seed = gr.Dropdown(SEEDS, value=42, label="시드", scale=0, min_width=100)
        tl = gr.Number(value=60, precision=0, minimum=5, label="솔버 시간(초) · 벤치마크 기본 60", scale=1, min_width=210)
        rag = gr.Checkbox(value=True, label="지식 검색 (RAG)", scale=0, min_width=150)
    case = gr.Markdown(case_md(c0), elem_classes="summary-md")
    with gr.Row():
        go1 = gr.Button("1단계 실행 · 정규편성", variant="primary")
        go2 = gr.Button("2단계 실행 · 재편성 (사건 공개일부터)", interactive=False)
    with gr.Row(equal_height=False):
        with gr.Column(scale=1):
            chat = gr.Chatbot(height=480, label="진행 상황", elem_classes="schedule-chat",
                              placeholder="1단계 → 2단계 순서로 실행하세요. 되묻기·승인 없이 벤치마크와 같은 방식으로 "
                                          "돌고, 점수는 벤치마크 평가기로 냅니다.")
        with gr.Column(scale=1):
            summary = gr.Markdown(summary_md(c0, sess.value))
    with gr.Tabs():
        with gr.Tab("입력 문장과 해석 대조"):
            stage_view = gr.Radio(["1단계 입력", "2단계 입력"], value="1단계 입력", show_label=False)
            table = gr.Dataframe(headers=IN_COLS, value=input_rows(c0, 1, None), wrap=True, max_height=460,
                                 elem_classes="bench-inputs",
                                 column_widths=["5%", "10%", "6%", "37%", "18%", "18%", "6%"])
        with gr.Tab("근무표"):
            roster = gr.HTML(roster_html(None, None))
    pick = [iid, scenario, seed]
    for ctrl in pick:
        ctrl.change(on_case, pick, [case, sess, chat, summary, stage_view, table, roster, go1, go2])
    run_in = [chat, sess, iid, scenario, seed, tl, rag]
    run_out = [chat, sess, summary, stage_view, table, roster, go1, go2]
    go1.click(run_stage(1), run_in, run_out)
    go2.click(run_stage(2), run_in, run_out)
    stage_view.input(on_view, [stage_view, sess, *pick], table)
