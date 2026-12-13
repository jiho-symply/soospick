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
    reqs = inst["initial_requests"]
    head = sum((r.get("speaker") or {}).get("role") == "head_nurse" for r in reqs)
    events = c["case"]["events"]
    who = sorted({speaker_text(inst, e["message"]["speaker"]) for e in events})
    return (f"**사례** `{c['case']['scenario_id']}` · {load_scenario(c['scenario'])['description']}\n\n"
            f"- **1단계** {_md_date(inst['start_date'])} 월초 편성 · 입력 요청 {len(reqs)}건 "
            f"(수간호사 지시 {head}, 간호사 희망 {len(reqs) - head})\n"
            f"- **2단계** {_md_date(c['event_date'])} 사건 공개 후 재편성 · 입력 사건 {len(events)}건 · 보낸 사람 {', '.join(who)}\n"
            f"- 시드는 2단계 사건의 공개일과 대상 간호사를 정합니다. 1단계 입력은 시드와 상관없이 같습니다.")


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


def _bool(valid, errors):
    if valid is None:
        return "—"
    return ("✅ 유효" if valid else "❌ 무효") + (f" (필수 위반 {fmt(int(errors))}건)" if errors is not None else "")


def stage_md(c: dict, stage: int, run: dict | None) -> str:
    name = "1단계 · 월초 편성" if stage == 1 else f"2단계 · {_md_date(c['event_date'])} 재편성"
    if c["event_date"] is None and stage == 2:
        return f"#### {name}\n\n이 사례에는 사건이 없습니다."
    o = stored("oracle", c["iid"], c["scenario"], c["seed"], STAGES[stage])
    if run is None:
        hint = "1단계를 먼저 실행하세요." if stage == 2 else "실행 전입니다."
        return f"#### {name}\n\n{hint}" + (f" 저장된 Oracle soft 비용 {fmt(o.get('soft_total'))}." if o else "")
    res, ev, parse = run["res"], run["ev"], run["parse"]
    rate = parse.get("exact_match_rate")
    parse_txt = (f"{parse['exact_matches']}/{parse['expected_count']} ({rate:.0%})" if rate is not None else "—")
    tok = res.prompt_tokens + res.completion_tokens
    rows = [("상태", res.status, (o or {}).get("status")),
            ("유효성", _bool(ev.get("valid"), ev.get("hard_error_count")),
             _bool((o or {}).get("valid"), (o or {}).get("hard_errors")) if o else "—"),
            ("soft 비용 (낮을수록 좋음)", fmt(ev.get("soft_total")), fmt((o or {}).get("soft_total"))),
            ("Oracle 대비 격차", _pct(ev.get("optimality_gap_pct")), "기준" if o else "—")]
    if stage == 2:
        rows.append(("바뀐 칸 (1단계 표 대비)", fmt(ev.get("changes_from_base")), fmt((o or {}).get("changes"))))
    rows += [("나이트 횟수 편차", fmt(ev.get("night_std")), fmt((o or {}).get("night_std"))),
             ("주말 근무 편차", fmt(ev.get("weekend_std")), fmt((o or {}).get("weekend_std"))),
             ("해석 정확도 (운영 지시 제외)", parse_txt, "정답 요청 사용"),
             ("소요 시간", f"{res.elapsed_sec:.1f}초", f"{(o or {}).get('elapsed_sec') or 0:.1f}초" if o else "—"),
             ("재시도 · 토큰", f"{res.retry_count}회 · {tok:,}", f"{int((o or {}).get('retry_count') or 0)}회 · "
              f"{int((o or {}).get('tokens') or 0):,}" if o else "—")]
    lines = [f"#### {name}", "| 기준 | 에이전트 (이번 실행) | Oracle (저장된 결과) |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {c_ if c_ is not None else '—'} |" for a, b, c_ in rows]
    note = (f"Oracle: 정답 요청으로 같은 모델을 푼 결과 · {o['source']}" if o
            else "저장된 Oracle 결과에 이 사례가 없어 격차를 계산하지 않았습니다.")
    if (ev.get("optimality_gap_pct") or 0) < 0:
        note += "\n\n음수 격차: 저장된 Oracle도 시간 제한 안에서 찾은 해(최적 증명 아님)라 에이전트가 더 낮을 수 있습니다."
    if ev.get("hard_errors"):
        note += f"\n\n필수 위반 예: {ev['hard_errors'][:3]}"
    if parse.get("missing_ids"):
        note += f"\n\n해석하지 못한 요청: {', '.join(parse['missing_ids'][:10])}"
    return "\n".join(lines) + f"\n\n<small>{note}</small>"


def summary_md(c: dict, sess: dict) -> str:
    return stage_md(c, 1, sess.get(1)) + "\n\n" + stage_md(c, 2, sess.get(2))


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
            label = f"(1단계 실행 · 월초 요청 {len(obs['requests'])}건)"
        else:
            base = (sess.get(1) or {}).get("res")
            if not base or not base.roster or not c["event_date"]:
                yield (history, sess, gr.update(), gr.update(), gr.update(), gr.update(), *_buttons(c, sess))
                return
            prev, as_of = base.roster, c["event_date"]
            obs = get_observation(c["case"], as_of, prev)
            label = f"(2단계 실행 · {_md_date(as_of)} 사건 {len(obs['new_events'])}건, 이전 요청 해석은 재사용)"
        state = P.initial_state(obs, mode="bench", use_rag=bool(rag), max_retries=2, time_limit=float(tl))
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
        history[slot] = tracker.message()
        res = P.to_result(final, time.perf_counter() - t0)
        o = stored("oracle", iid, scenario, seed, STAGES[stage])
        ev = evaluate_roster(res.roster, inst, previous_roster=prev, as_of=as_of,
                             expected_requests=c["expected"][stage],
                             oracle_obj=(o or {}).get("soft_total"))
        parse = evaluate_parsed_requests(res.parsed_requests, c["expected"][stage])
        sess[stage] = {"res": res, "ev": ev, "parse": parse}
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
    c0 = case_of(INSTANCES[0], "compound_disruption", 42)
    sess = gr.State(new_session(INSTANCES[0], "compound_disruption", 42))
    gr.Markdown("데이터 사례를 골라 벤치마크와 같은 방식(되묻기·승인 없음)으로 단계별로 돌립니다. "
                "**1단계**가 끝나야 **2단계**를 누를 수 있습니다. 점수는 벤치마크 평가기로 계산하고, "
                "Oracle은 `bench/results`에 저장된 결과와 비교합니다.")
    with gr.Row():
        iid = gr.Dropdown(INSTANCES, value=INSTANCES[0], label="병동")
        scenario = gr.Dropdown([(f"{s}: {load_scenario(s)['description']}", s) for s in SCENARIOS],
                               value="compound_disruption", label="시나리오")
        seed = gr.Dropdown(SEEDS, value=42, label="시드")
        tl = gr.Number(value=15, precision=0, minimum=5, maximum=120, label="솔버 시간(초)")
        rag = gr.Checkbox(value=True, label="지식 검색")
    case = gr.Markdown(case_md(c0))
    with gr.Row():
        go1 = gr.Button("1단계 실행 · 월초 편성", variant="primary")
        go2 = gr.Button("2단계 실행 · 사건 공개일 재편성", interactive=False)
    with gr.Row():
        with gr.Column(scale=2):
            chat = gr.Chatbot(height=520, label="진행 상황")
        with gr.Column(scale=3):
            summary = gr.Markdown(summary_md(c0, sess.value))
            stage_view = gr.Radio(["1단계 입력", "2단계 입력"], value="1단계 입력", label="입력 문장과 해석 대조")
            table = gr.Dataframe(headers=IN_COLS, value=input_rows(c0, 1, None), wrap=True, max_height=420,
                                 column_widths=["6%", "13%", "8%", "35%", "16%", "16%", "6%"])
            with gr.Accordion("근무표", open=False):
                roster = gr.HTML(roster_html(None, None))
    pick = [iid, scenario, seed]
    for ctrl in pick:
        ctrl.change(on_case, pick, [case, sess, chat, summary, stage_view, table, roster, go1, go2])
    run_in = [chat, sess, iid, scenario, seed, tl, rag]
    run_out = [chat, sess, summary, stage_view, table, roster, go1, go2]
    go1.click(run_stage(1), run_in, run_out)
    go2.click(run_stage(2), run_in, run_out)
    stage_view.input(on_view, [stage_view, sess, *pick], table)
