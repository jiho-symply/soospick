"""Offline stand-in for the LLM, for tests only.

It checks the pipeline wiring, retries and contracts without an API key. It reads only the
fixed sentence forms of the current data set, so it says nothing about how well a real LLM
interprets requests. Faults can be injected to exercise the retry and drop paths.
"""
from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

ALL = ["Early", "Day", "Late", "Night"]


def read_request(raw: dict) -> dict:
    t, rid, sp = raw["text"], raw["request_id"], raw["speaker"]
    shift = re.search(r"\((Early|Day|Late|Night)\)", t)
    if sp["role"] == "head_nurse" and "자격" in t and "늘려" in t:
        return {"request_id": rid, "kind": "coverage_change", "dates": [int(re.search(r"(\d+)일", t).group(1))],
                "shifts": [shift.group(1)], "skill": re.search(r"(\w+) 자격", t).group(1), "delta": 1}
    if sp["role"] == "head_nurse":
        return {"request_id": rid, "kind": "planning_instruction",
                "policy_refs": ["coverage", "forbidden_successions", "contracts", "shift_types"]}
    if "가능하면" in t:
        return {"request_id": rid, "kind": "preference", "nurse_id": sp["nurse_id"],
                "dates": [int(re.search(r"(\d+)일", t).group(1))],
                "shifts": [shift.group(1)] if shift else ALL, "strength": "soft"}
    if "오늘" in t:
        dates = ["오늘"]
    elif m := re.search(r"(\d+)~(\d+)일", t):
        dates = list(range(int(m.group(1)), int(m.group(2)) + 1))
    else:
        dates = [int(re.search(r"(\d+)일", t).group(1))]
    return {"request_id": rid, "kind": "unavailability", "nurse_id": sp["nurse_id"], "dates": dates,
            "shifts": ALL, "strength": "hard"}


class RuleLLM(BaseChatModel):
    """faults: request_id -> number of attempts to answer with a broken record ("D" shift)."""
    faults: dict = {}
    spec_override: Any = None          # first compose answer, e.g. a spec with a fake quote
    log: list = []

    @property
    def _llm_type(self) -> str:
        return "rule-fake"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        system, human = str(messages[0].content), str(messages[-1].content)
        if "해석기" in system:
            kind, msg = "interpret", self._interpret(human)
        elif "수리모델" in system:
            kind, msg = "compose", self._compose(human)
        else:
            kind, msg = "explain", AIMessage(content="- 필수 조건 위반 없음 [검증]")
        self.log.append(kind)
        msg.usage_metadata = {"input_tokens": len(system + human) // 3, "output_tokens": 50, "total_tokens": 0}
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def _interpret(self, human: str) -> AIMessage:
        block = human.split("[해석할 요청]", 1)[1].split("\n", 1)[1]
        out = []
        for line in block.splitlines():
            if not line.startswith("{"):
                break
            raw = json.loads(line)
            rec = read_request(raw)
            if self.faults.get(raw["request_id"], 0) > 0:
                self.faults[raw["request_id"]] -= 1
                rec["shifts"] = ["D"]
            out.append(rec)
        return AIMessage(content=json.dumps({"requests": out, "uncertain": []}, ensure_ascii=False))

    def _compose(self, human: str) -> AIMessage:
        args = json.loads(human.split("[기본 사양]\n", 1)[1].split("\n", 1)[0])
        if self.spec_override is not None:
            args["spec"].update(self.spec_override)
            self.spec_override = None
        return AIMessage(content="", tool_calls=[{"name": "solve_roster", "args": args, "id": "call_1"}])
