"""Live progress of one pipeline run: a step timeline with elapsed time and a one-line summary
per finished step, shown inside the chat while the graph runs.

The graph runs in a worker thread; LangGraph "tasks" events (step start / finish, with the
step's input state and its update) arrive through a queue, and the chat is redrawn at least
once a second so long LLM calls visibly keep counting.
"""
from __future__ import annotations

import queue
import threading
import time
from collections import Counter

from agent import pipeline as P
from agent.spec import default_spec

KIND = {"preference": "희망", "unavailability": "근무 불가", "coverage_change": "인원 변경",
        "planning_instruction": "운영 지시", "replace": "변경", "cancel": "취소"}


def _n(x) -> str:
    return f"{x:,}" if isinstance(x, int) else str(x)


def _tokens(r: dict) -> str:
    if not r.get("llm_calls"):
        return ""
    return f" · LLM {r['llm_calls']}회, 토큰 {_n(r.get('tokens_in', 0))}→{_n(r.get('tokens_out', 0))}"


def summarize(node: str, s: dict, r: dict | None, interrupts: list) -> str:
    """One line for a finished step. s = the state the step received, r = its update."""
    if interrupts:
        value = getattr(interrupts[0], "value", interrupts[0])
        kind = value.get("type") if isinstance(value, dict) else None
        return "수간호사 답변 대기" if kind == "clarify" else "수간호사 승인 대기"
    r = r or {}
    code = r.get("code")
    if node == "intake":
        total = len(s["observation"]["requests"])
        new = len(r.get("pending") or [])
        what = "재편성" if r.get("problem") == "rerostering" else "정규편성"
        reuse = f" · 앞서 해석한 {total - new}건 재사용" if total > new else ""
        return f"{what} · 받은 요청 {total}건 중 새로 해석할 {new}건{reuse}"
    if node == "interpret":
        if code == "fail":
            return r.get("message", "실패")
        drafts = r.get("drafts") or []
        if not drafts and not r.get("uncertain") and not r.get("failed"):
            return "새로 해석할 요청 없음"
        kinds = Counter(KIND.get(d.get("kind"), str(d.get("kind"))) for d in drafts)
        parts = [f"레코드 {len(drafts)}개 (" + " · ".join(f"{k} {v}" for k, v in kinds.items()) + ")"]
        if r.get("uncertain"):
            parts.append(f"모호 {len(r['uncertain'])}건")
        if r.get("failed"):
            parts.append(f"형식 오류 {len(r['failed'])}건")
        new_k = [k for k in r.get("knowledge_ids") or [] if k not in (s.get("knowledge_ids") or [])]
        if new_k:
            parts.append(f"참고 지식 {len(new_k)}개")
        return " · ".join(parts) + _tokens(r)
    if node == "check_requests":
        if code == "ok":
            dropped = r.get("dropped") or []
            return f"유효 요청 {len(r.get('active') or [])}건 확정" + (f" · 뺀 희망 {len(dropped)}건" if dropped else "")
        if code == "UNCLEAR":
            return "확인 필요: " + ", ".join(r.get("questions") or {})
        fb = r.get("feedback") or {}
        if r.get("message"):
            return r["message"][:160]
        return "다시 해석: " + "; ".join(f"{rid} {(m or [''])[0][:50]}" for rid, m in list(fb.items())[:3])
    if node == "clarify":
        return "답변을 받아 다시 해석"
    if node == "compose_model":
        if code == "fail":
            return r.get("message", "실패")[:160]
        args = (r.get("tool_call") or {}).get("args")
        if not isinstance(args, dict) or not isinstance(args.get("spec"), dict):
            return "도구 호출 형식 확인 필요" + _tokens(r)
        spec = args["spec"]
        try:
            base = default_spec(s["observation"]["instance"], s["problem"], s.get("active") or []).objective
            changed = [f"{k} {base.get(k)}→{w}" for k, w in (spec.get("objective") or {}).items() if base.get(k) != w]
        except Exception:  # noqa: BLE001 - a malformed call is reported by the next step
            changed = []
        opts = [k for k, v in (spec.get("options") or {}).items() if v]
        bits = [f"solve_roster 호출 · 솔버 {args.get('solver') or s.get('default_solver')}",
                "가중치 " + (", ".join(changed[:4]) if changed else "기본값")]
        if opts:
            bits.append("선택 요소 " + ", ".join(opts))
        return " · ".join(bits) + _tokens(r)
    if node == "check_model":
        if code == "ok":
            return f"모델 사양 통과 · 솔버 {r.get('solver')}"
        if code == "SHORTAGE":
            return f"풀기 전 인원 부족 발견 ({len(r.get('shortage') or [])}곳)"
        return "다시 구성: " + "; ".join((r.get("compose_feedback") or [])[:2])[:160]
    if node == "solve":
        si = r.get("solver_info") or {}
        size = si.get("size") or {}
        return (f"{si.get('solver')} {si.get('status')} {si.get('seconds')}초 · 변수 {_n(size.get('vars', 0))}, "
                f"제약 {_n(size.get('rows', 0))}")
    if node == "review":
        rv = r.get("review") or {}
        if not rv.get("valid"):
            return f"검증 실패: {str(rv.get('errors'))[:120]}"
        ch = rv.get("changes_from_base")
        return f"필수 위반 0 · soft 비용 {_n(rv.get('soft_total'))}" + (f" · 바뀐 칸 {ch}" if ch is not None else "")
    if node == "diagnose":
        return (r.get("diagnosis") or "").split("\n")[0][:160]
    if node == "explain":
        return "결과 설명 작성" + _tokens(r)
    if node == "approve":
        return "승인 반영" if r.get("status") != "error" else "승인 보류"
    return ""


class Tracker:
    def __init__(self):
        self.t0 = time.perf_counter()
        self.steps: list[dict] = []     # {id, node, t0, t1, note}
        self.done = False

    def start(self, ev: dict, at: float | None = None) -> None:
        self.steps.append({"id": ev["id"], "node": ev["name"], "input": ev.get("input") or {},
                           "t0": at or time.perf_counter(), "t1": None, "note": ""})

    def finish(self, ev: dict, at: float | None = None) -> None:
        step = next((x for x in reversed(self.steps) if x["id"] == ev["id"]), None)
        if not step:
            return
        step["t1"] = at or time.perf_counter()
        if ev.get("error"):
            step["note"] = f"오류: {str(ev['error'])[:160]}"
        else:
            try:
                step["note"] = summarize(ev["name"], step["input"], ev.get("result"), ev.get("interrupts") or [])
            except Exception as e:  # noqa: BLE001 - a summary must never stop the run
                step["note"] = f"(요약 실패: {type(e).__name__})"
        step.pop("input", None)

    def elapsed(self) -> float:
        return time.perf_counter() - self.t0

    def markdown(self) -> str:
        now = time.perf_counter()
        lines = []
        for i, x in enumerate(self.steps, 1):
            label = P.LABELS.get(x["node"], x["node"])
            if x["t1"] is None:
                lines.append(f"{i}. ⏳ **{label}** · {now - x['t0']:.0f}초째 진행 중…")
            else:
                lines.append(f"{i}. ✅ **{label}** · {x['t1'] - x['t0']:.1f}초 — {x['note']}")
        if not lines:
            lines.append("⏳ 시작하는 중…")
        return "\n".join(lines)

    def message(self) -> dict:
        n = len(self.steps)
        if self.done:
            meta = {"title": f"작업 과정 · {n}단계 · {self.elapsed():.0f}초", "status": "done"}
        else:
            current = next((P.LABELS.get(x["node"], x["node"]) for x in reversed(self.steps) if x["t1"] is None), "")
            meta = {"title": f"작업 중 · {self.elapsed():.0f}초" + (f" · {current}" if current else ""),
                    "status": "pending"}
        return {"role": "assistant", "content": self.markdown(), "metadata": meta}


def run_live(app, inp, config: dict, tracker: Tracker):
    """Run the graph in a thread; yield after every step event and at least once a second.

    Raises the graph's exception, if any, after the last yield.
    """
    q: queue.Queue = queue.Queue()

    def work():
        try:
            for ev in app.stream(inp, config, stream_mode="tasks"):
                q.put(("ev", (ev, time.perf_counter())))   # time the step here, not when the page catches up
        except BaseException as e:  # noqa: BLE001 - handed to the caller
            q.put(("error", e))
        finally:
            q.put(("end", None))

    threading.Thread(target=work, daemon=True).start()
    error = None
    while True:
        try:
            kind, payload = q.get(timeout=1.0)
        except queue.Empty:
            yield
            continue
        if kind == "ev":
            ev, at = payload
            (tracker.finish if "result" in ev or "error" in ev else tracker.start)(ev, at)
            if q.empty():               # redraw once per burst of events
                yield
        elif kind == "error":
            error = payload
        else:
            break
    tracker.done = True
    if error is not None:
        raise error
