"""Offline stand-in for the LLM, for tests only.

It checks the pipeline wiring, retries and contracts without an API key. It reads only the
fixed sentence forms of the current data set, so it says nothing about how well a real LLM
interprets requests. Faults can be injected to exercise the retry and drop paths.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

ALL = ["Early", "Day", "Late", "Night"]


def _read_dates(text: str, received_on: str) -> list:
    """Only the documented date forms emitted by data.wording, not a general parser."""
    reference = date.fromisoformat(received_on)
    relative = {"오늘": 0, "내일": 1, "모레": 2}
    duration = re.search(r"(오늘|내일|모레|\d+일)부터\s*(\d+일|이틀|사흘|나흘|닷새)간", text)
    if duration:
        start, count = duration.groups()
        start = (reference + timedelta(days=relative[start]) if start in relative
                 else reference.replace(day=int(start[:-1])))
        count = ({"이틀": 2, "사흘": 3, "나흘": 4, "닷새": 5}.get(count)
                 or int(count[:-1]))
        return [(start + timedelta(days=i)).isoformat() for i in range(count)]
    for pattern in (r"(\d+)~(\d+)일", r"(\d+)일부터\s*(\d+)일까지"):
        if match := re.search(pattern, text):
            return list(range(int(match.group(1)), int(match.group(2)) + 1))
    if match := re.search(r"오늘|내일|모레", text):
        return [(reference + timedelta(days=relative[match.group()])).isoformat()]
    days = list(dict.fromkeys(int(d) for d in re.findall(r"(\d+)일", text)))
    if not days:
        raise ValueError("Test reader does not recognize a date: " + text)
    return days


def _read_shifts(text: str) -> list:
    aliases = {"Early": r"(?<![A-Za-z])Early(?![A-Za-z])|얼리",
               "Day": r"(?<![A-Za-z])Day(?![A-Za-z])|데이",
               "Late": r"(?<![A-Za-z])Late(?![A-Za-z])|이브닝",
               "Night": r"(?<![A-Za-z])Night(?![A-Za-z])|나이트|야간"}
    return [shift for shift, pattern in aliases.items() if re.search(pattern, text, re.I)] or ALL


def read_request(raw: dict) -> dict:
    t, rid, sp = raw["text"], raw["request_id"], raw["speaker"]
    named = re.search(r"간호사(\d+)", t) if sp["role"] == "head_nurse" else None
    if named and not ("자격" in t and "늘려" in t):   # demo ward: 간호사k is Nk (data texts never name nurses)
        sp = {"role": "nurse", "nurse_id": f"N{int(named.group(1))}"}
    if sp["role"] == "head_nurse" and not ("자격" in t and "늘려" in t):
        return {"request_id": rid, "kind": "planning_instruction",
                "policy_refs": ["coverage", "forbidden_successions", "contracts", "shift_types"]}
    dates = _read_dates(t, raw["received_on"])
    shifts = _read_shifts(t)
    if sp["role"] == "head_nurse" and "자격" in t and "늘려" in t:
        return {"request_id": rid, "kind": "coverage_change", "dates": dates,
                "shifts": shifts, "skill": re.search(r"(\w+) 자격", t).group(1),
                "delta": int(re.search(r"(\d+)명", t).group(1))}
    if any(cue in t for cue in ("가능하면", "되도록", "가급적", "여건이 되면", "여유가 있으면",
                                "희망", "사정이 허락하면", "무리가 없다면", "가능할 때", "필수 조건은 아니")):
        return {"request_id": rid, "kind": "preference", "nurse_id": sp["nurse_id"],
                "dates": dates, "shifts": shifts, "strength": "soft"}
    return {"request_id": rid, "kind": "unavailability", "nurse_id": sp["nurse_id"], "dates": dates,
            "shifts": shifts, "strength": "hard"}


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
