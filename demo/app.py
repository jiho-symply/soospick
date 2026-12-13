"""Local Gradio demo: python -m demo.app  (then open http://127.0.0.1:7860)

Two tabs on the same LangGraph pipeline (agent/pipeline.py):
- 직접 입력 (custom_tab.py): build a small ward, type requests, approve rosters (demo mode).
- 벤치마크 사례 (bench_tab.py): run one data-set case stage by stage in bench mode, scored like
  bench/run_bench.py and compared with saved Oracle results.
Both show a live step timeline in the chat while the agent works (progress.py).
"""
from __future__ import annotations

import html
import os

import gradio as gr

from . import bench_tab, custom_tab
from .winter import style

# Page header: edit these to change the title shown at the top of the demo.
TITLE = "간호사 교대근무 스케줄링 Agent"
SUBTITLE = "수쌤 저 크리스마스에 쉬고 싶어욤^^"
FESTIVE = "크리스마스"  # this word in SUBTITLE is drawn letter by letter in red and green
BADGE = "INRC-II 기반 합성 데이터"


def _festive(text: str, word: str = FESTIVE) -> str:
    """Escape text and colour each letter of `word` red, green, red, ..."""
    out = html.escape(text)
    if word and word in text:
        letters = "".join(f'<span class="{"x-red" if i % 2 == 0 else "x-green"}">{html.escape(ch)}</span>'
                          for i, ch in enumerate(word))
        out = out.replace(html.escape(word), letters)
    return out


def header_html(title: str = TITLE, subtitle: str = SUBTITLE, badge: str = BADGE) -> str:
    """Title banner; any part may be empty."""
    e = html.escape
    chip = f'<span class="badge">{e(badge)}</span>' if badge else ""
    sub = f'<div class="sub">{_festive(subtitle)}</div>' if subtitle else ""
    return f'<header class="demo-title"><h1>{e(title)}{chip}</h1>{sub}</header>'


def build() -> gr.Blocks:
    with gr.Blocks(title=TITLE) as app:
        gr.HTML(header_html(), elem_classes="demo-head")
        with gr.Tabs():
            with gr.Tab("직접 입력"):
                custom_tab.build()
            with gr.Tab("벤치마크 사례"):
                bench_tab.build()
    return app


def _auth() -> tuple[str, str] | None:
    """DEMO_AUTH="id:password" from .env. A share link is public, so it needs one."""
    user, _, pw = os.getenv("DEMO_AUTH", "").partition(":")
    return (user, pw) if user and pw else None


if __name__ == "__main__":
    share = os.getenv("DEMO_SHARE") == "1"
    if share and _auth() is None:
        raise SystemExit("DEMO_SHARE=1 needs DEMO_AUTH=id:password in .env "
                         "(anyone with the link would use your LLM quota).")
    build().launch(server_name="127.0.0.1", server_port=int(os.getenv("DEMO_PORT", "7860")),
                   inbrowser=os.getenv("DEMO_OPEN") == "1", share=share, auth=_auth(),
                   auth_message=f"{TITLE} 데모 · 팀에서 받은 아이디와 비밀번호를 넣어 주세요.", **style())
