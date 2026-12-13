"""Rendering shared by both tabs: roster grid, run summary, request tables."""
from __future__ import annotations

import html
from collections import Counter
from datetime import date

from agent import llm as L
from agent.inrc2_model import realistic_enabled
from agent.spec import default_spec
from data.instances import days_between

SHORT = {"Early": "E", "Day": "D", "Late": "L", "Night": "N"}
COLORS = {"Early": "#fde68a", "Day": "#fed7aa", "Late": "#bfdbfe", "Night": "#c4b5fd"}
OFF_COLOR = "#f3f4f6"
WEEK = "월화수목금토일"
KIND = {"preference": "희망", "unavailability": "근무 불가", "coverage_change": "인원 변경",
        "planning_instruction": "운영 지시", "replace": "변경", "cancel": "취소"}
REQ_COLS = ["요청", "종류", "간호사", "날짜", "근무조", "자격·증감", "강도", "이번 실행"]


def _cell(row: dict | None) -> tuple:
    if not row or row.get("shift") not in SHORT:
        return None, None
    return row["shift"], row.get("skill")


def roster_html(inst: dict | None, roster: list | None, prev: list | None = None, as_of: str | None = None) -> str:
    if not inst or not roster:
        return "<p style='color:#666'>아직 근무표가 없습니다.</p>"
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
        nid, tds, work, nights, mine = n["nurse_id"], [], 0, 0, 0
        for d in dates:
            s, k = now.get((nid, d), (None, None))
            old = before.get((nid, d), (None, None))
            diff = prev is not None and old != (s, k)
            mine += diff
            work += s is not None
            nights += s == "Night"
            border = "outline:2px solid #dc2626;outline-offset:-2px;" if diff else ""
            title = f"{s} / {k}" if s else "휴무"
            if diff:
                title += " · 이전 " + (f"{old[0]} / {old[1]}" if old[0] else "휴무")
            tds.append(f"<td title='{title}' style='background:{COLORS.get(s, OFF_COLOR)};{border}'>{SHORT.get(s, '')}</td>")
        changed += mine
        extra = f"<td style='color:#b91c1c!important'>{mine or ''}</td>" if prev is not None else ""
        rows.append(f"<tr><th>{html.escape(n.get('name') or nid)} <small>{nid}</small></th>{''.join(tds)}"
                    f"<td>{work}</td><td>{nights}</td>{extra}</tr>")
    legend = "E Early · D Day · L Late · N Night · 빈칸 휴무 · 칸에 마우스를 올리면 자격 표시"
    if as_of:
        legend += " · 회색 날짜 = 고정된 과거"
    if prev is not None:
        legend += f" · 빨간 테두리 = 비교 기준에서 바뀐 칸 {changed}개 (근무조 또는 자격, 마우스를 올리면 이전 값)"
    return ("<style>.rt{border-collapse:collapse;width:auto!important}"
            ".rt td,.rt th{border:1px solid #9ca3af;padding:1px 4px;text-align:center;font-size:11px;"
            "white-space:nowrap;min-width:0!important}.rt td{color:#111!important;font-weight:600}</style>"
            f"<div style='overflow-x:auto'><table class='rt'><tr><th></th>{''.join(head)}<th>근무</th><th>N</th>"
            + ("<th>바뀜</th>" if prev is not None else "") + "</tr>"
            f"{''.join(rows)}</table></div><p><small>{legend}</small></p>")


def fmt(x, digits=2):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:,.0f}" if x.is_integer() else f"{x:,.{digits}f}"
    if isinstance(x, int):
        return f"{x:,}"
    return str(x)


def info_md(v: dict | None) -> str:
    if not v:
        return ""
    problem = v.get("problem")
    head = f"**상태** `{v.get('status') or '진행 중'}` · " + ("재편성" if problem == "rerostering" else "정규편성")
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
        lines.append("**현실 근무 보정** " + ("켜짐 · 나이트 최대 3연속, 나이트 뒤 이틀 쉬고 얼리·데이, 역할별 공정성 "
                                         "(soft 비용은 평가기 기준이라 보정 비용은 빠짐)" if realistic_enabled()
                                         else "꺼짐 (REALISTIC_ROSTER=0) · 목적식 = 평가기 soft 비용"))
    si = v.get("solver_info")
    if si:
        lines.append(f"**솔버 결과** {si['solver']} {si['status']} {si['seconds']}초 · 변수 {si['size']['vars']} · "
                     f"제약 {si['size']['rows']}")
    rv = v.get("review")
    if rv and rv.get("valid"):
        lines.append(f"**독립 검증** 필수 위반 0 · soft 비용 {fmt(rv.get('soft_total'))}"
                     + (f" · 바뀐 칸 {rv['changes_from_base']}" if rv.get("changes_from_base") is not None else "")
                     + f" · 나이트 편차 {fmt(rv.get('night_std'))} · 주말 편차 {fmt(rv.get('weekend_std'))}")
        if rv.get("max_consec_night") is not None:
            lines.append(f"**현실 근무 지표** 최대 연속 나이트 {rv['max_consec_night']} · 나이트→휴무 1일→얼리·데이 "
                         f"{rv['n_1off_ed_count']}회 · 나이트 횟수 차(최다−최소) {fmt(rv.get('night_spread'))} · "
                         f"하루짜리 휴무 {rv['one_day_off_count']}회")
    elif rv:
        lines.append(f"**독립 검증** 실패: {rv.get('errors')}")
    if v.get("dropped"):
        lines.append("**뺀 희망 요청** " + ", ".join(v["dropped"]))
    if v.get("knowledge_ids"):
        lines.append("**검색한 지식** " + ", ".join(v["knowledge_ids"]))
    return "\n\n".join(lines)


def days(ds) -> str:
    return ", ".join(f"{int(str(d)[5:7])}/{int(str(d)[8:])}" if len(str(d)) == 10 else str(d) for d in ds or [])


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
        rows.append([r["request_id"], KIND.get(r["kind"], r["kind"]), r.get("nurse_id") or "", days(r.get("dates")),
                     ", ".join(r.get("shifts") or []), extra, r.get("strength") or "",
                     "새로 해석" if r["request_id"] in new else ""])
    return rows


def record_text(r: dict | None) -> str:
    """Compact one-line form of a normalized request, for gold-vs-agent tables."""
    if not r:
        return "—"
    kind = r.get("kind")
    if kind == "planning_instruction":
        return "운영 지시"
    parts = [KIND.get(kind, str(kind))]
    if r.get("strength"):
        parts[0] += f"({r['strength']})"
    if r.get("nurse_id"):
        parts.append(r["nurse_id"])
    if r.get("dates"):
        parts.append(days(sorted(r["dates"])))
    sh = r.get("shifts") or []
    if sh:
        parts.append("전 근무" if len(sh) == 4 else "/".join(SHORT.get(s, s) for s in sh))
    if r.get("skill"):
        parts.append(r["skill"] + (f" {r['delta']:+d}" if r.get("delta") is not None else ""))
    if r.get("target_request_id"):
        parts.append(f"대상 {r['target_request_id']}")
    return " · ".join(parts)


def speaker_text(inst: dict, speaker: dict) -> str:
    if (speaker or {}).get("role") == "head_nurse":
        return "수간호사"
    nid = (speaker or {}).get("nurse_id")
    name = next((n.get("name") for n in inst["nurses"] if n["nurse_id"] == nid), None)
    return f"{name} ({nid})" if name else str(nid)
