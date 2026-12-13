"""Change-cap comparison for the last rerostering run (solver only, no LLM).

The case the agent just modelled is solved again with only the change cap varied: the
fewest changes possible, that minimum, the minimum plus a few cells, and the agent's own
run. To set a cap in words, send it in the chat as the head nurse ("바뀌는 칸은 8칸 이내로");
the modelling step then adds change_cap with that sentence as its quote.
"""
from __future__ import annotations

import gradio as gr

from agent import checks
from agent.inrc2_model import build_model, decode
from agent.spec import ChangeCap, ModelSpec
from solvers import solve

INTRO = """**마지막 재편성 사례를 솔버로만 다시 풉니다** (LLM 미사용)
- 그대로 두는 것: 요청, 모델 사양, 기준일
- 바꾸는 것: 바뀌는 칸 수의 상한
- 비교하는 안
  - **최소 변경 수**: soft 비용은 보지 않고 바뀌는 칸만 가장 적게
  - **상한 = 최소**: 그 칸 수 안에서 soft 비용 최소
  - **상한 = 최소 + N**: 아래에서 정한 N칸을 더 허용하고 soft 비용 최소
  - **에이전트 결과**: 마지막 재편성 결과

상한을 말로 정하려면 수간호사로 "바뀌는 칸은 8칸 이내로 해 주세요"처럼 보내 보세요."""


def _solve(ctx: dict, spec: ModelSpec, time_limit: float, realistic: bool | None = None) -> dict:
    obs = ctx["observation"]
    inst, prev, as_of = obs["instance"], obs["current_roster"], obs["as_of"]
    built = build_model(inst, ctx["active"], spec, previous_roster=prev, as_of=as_of, realistic=realistic)
    res = solve(built.model, ctx["solver"], time_limit)
    out = {"status": res.status, "roster": None, "review": None}
    if res.status in ("OPTIMAL", "FEASIBLE"):
        roster = decode(built, res.values)
        rv = checks.review(roster, inst, ctx["records"], previous_roster=prev, as_of=as_of)
        if rv["valid"]:
            out.update(roster=roster, review=rv)
        else:
            out["status"] = "검증 실패"
    return out


def compare(ctx: dict, extra: int, time_limit: float) -> list[dict]:
    spec = ModelSpec.model_validate(ctx["spec"])
    fewest = spec.model_copy(deep=True)
    fewest.objective = {k: 0 for k in spec.objective} | {"changes": 1}
    fewest.options.change_cap = None
    fewest.options.fairness = None
    # realistic tuning off here: its penalties would outweigh the change weight of 1
    rows = [{"name": "최소 변경 수", "cap": "—", **_solve(ctx, fewest, time_limit, realistic=False)}]
    if rows[0]["review"]:
        low = rows[0]["review"]["changes_from_base"]
        for cap in dict.fromkeys([low, low + max(0, int(extra))]):
            capped = spec.model_copy(deep=True)
            capped.options.change_cap = ChangeCap(value=cap, quote="(비교 패널 입력)")
            rows.append({"name": f"상한 {cap}칸에서 비용 최소", "cap": cap, **_solve(ctx, capped, time_limit)})
    own = spec.options.change_cap
    rows.append({"name": "에이전트 결과", "cap": own.value if own else "없음", "status": ctx["status"].upper(),
                 "roster": ctx["roster"], "review": ctx["review"]})
    return rows


def advice(rows: list[dict]) -> str:
    """One closing sentence: what the extra cells buy, and which plan fits which goal."""
    capped = [r for r in rows if isinstance(r["cap"], int) and r["review"]]
    if len(capped) < 2:
        return ""
    lo, hi = capped[0], capped[-1]
    gain = lo["review"]["soft_total"] - hi["review"]["soft_total"]
    if gain <= 0:
        return f"칸을 더 허용해도 soft 비용이 줄지 않으니 '{lo['name']}' 안이 낫습니다."
    return (f"{hi['cap'] - lo['cap']}칸을 더 바꾸면 soft 비용이 {gain:,} 줄어듭니다. 공지한 표를 덜 흔들려면 "
            f"'{lo['name']}', 희망을 더 반영하려면 '{hi['name']}' 안을 고르세요.")


def table(rows: list[dict]) -> str:
    lines = ["| 안 | 변경 상한 | 상태 | 바뀐 칸 | soft 비용 |", "|---|---:|---|---:|---:|"]
    for r in rows:
        rv = r["review"] or {}
        lines.append(f"| {r['name']} | {r['cap']} | {r['status']} | {rv.get('changes_from_base', '—')} | "
                     f"{rv.get('soft_total', '—')} |")
    return "\n".join(lines)


def panel(sess_state, time_input, roster_html, *, accordion: bool = True) -> None:
    found = gr.State([])
    box = (gr.Accordion("변경 상한 비교 (마지막 재편성 사례, LLM 미사용)", open=False) if accordion
           else gr.Column())
    with box:
        gr.Markdown(INTRO)
        with gr.Row(equal_height=True):
            extra = gr.Number(value=4, precision=0, minimum=0, maximum=30, label="N · 최소보다 더 허용할 칸",
                              scale=1, min_width=200)
            go = gr.Button("비교 실행", scale=1, min_width=160)
        out = gr.Markdown()
        pick = gr.Radio([], label="근무표 보기")
        view = gr.HTML()

    def run(sess, extra_cells, tl):
        ctx = sess.get("compare")
        if not ctx:
            return "재편성 결과가 있어야 비교할 수 있습니다.", [], gr.update(choices=[], value=None), ""
        try:
            rows = compare(ctx, int(extra_cells or 0), float(tl))
        except Exception as e:  # noqa: BLE001
            return f"비교 실패: {type(e).__name__}: {str(e)[:200]}", [], gr.update(choices=[], value=None), ""
        names = [r["name"] for r in rows if r["roster"]]
        tip = advice(rows)
        return (table(rows) + (f"\n\n{tip}" if tip else ""), rows,
                gr.update(choices=names, value=names[0] if names else None), "")

    def show(sess, rows, name):
        ctx = sess.get("compare")
        hit = next((r for r in rows if r["name"] == name and r["roster"]), None)
        if not ctx or not hit:
            return ""
        obs = ctx["observation"]
        return roster_html(obs["instance"], hit["roster"], obs["current_roster"], obs["as_of"])

    go.click(run, [sess_state, extra, time_input], [out, found, pick, view])
    pick.change(show, [sess_state, found, pick], view)
