"""Local Gradio demo: python -m demo.app  (then open http://127.0.0.1:7860)

Two tabs on the same LangGraph pipeline (agent/pipeline.py):
- 직접 입력 (custom_tab.py): build a small ward, type requests, approve rosters (demo mode).
- 벤치마크 사례 (bench_tab.py): run one data-set case stage by stage in bench mode, scored like
  bench/run_bench.py and compared with saved Oracle results.
Both show a live step timeline in the chat while the agent works (progress.py).
"""
from __future__ import annotations

import os

import gradio as gr

from . import bench_tab, custom_tab
from .winter import style


def build() -> gr.Blocks:
    with gr.Blocks(title="soospick") as app:
        gr.Markdown("## soospick · 간호사 근무표 에이전트 (INRC-II 기반 합성 데이터)")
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
                   auth_message="soospick 데모 · 팀에서 받은 아이디와 비밀번호를 넣어 주세요.", **style())
