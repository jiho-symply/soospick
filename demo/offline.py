"""Demo with a rule-based stand-in LLM (no API): python -m demo.offline  - for UI checks only.

The stand-in reads only the fixed sentence forms of the data set, so it shows nothing about
how well a real LLM interprets requests. A typed sentence it cannot read comes back as a
question, which is enough to try the clarify and approve steps.
"""
from __future__ import annotations

import json
import os
import re

from langchain_core.messages import AIMessage

from agent import llm as L
from agent.tests.fakes import RuleLLM, _read_dates, read_request

from .app import build
from .winter import style


class OfflineLLM(RuleLLM):
    def _interpret(self, human: str) -> AIMessage:
        block = human.split("[해석할 요청]", 1)[1].split("\n", 1)[1]
        out, unclear = [], []
        for line in block.splitlines():
            if not line.startswith("{"):
                break
            raw = json.loads(line)
            for qa in raw.get("clarifications", []):
                raw["text"] += " " + qa["answer"]
            if (raw["speaker"]["role"] == "head_nurse" and not re.search(r"간호사\d+", raw["text"])
                    and re.search(r"쉬고 싶|병가|근무할 수 없|연차", raw["text"])):
                unclear.append({"request_id": raw["request_id"],
                                "question": "(오프라인) 대상 간호사를 '간호사3'처럼 알려 주세요."})
                continue
            try:
                record = read_request(raw)
                for qa in raw.get("clarifications", []):
                    if "기준일 전" in qa["question"] or "어느 날짜" in qa["question"]:
                        record["dates"] = _read_dates(qa["answer"], raw["received_on"])
                out.append(record)
            except (AttributeError, KeyError, ValueError):
                unclear.append({"request_id": raw["request_id"],
                                "question": "(오프라인) 이 문장 형식은 읽지 못합니다. 날짜를 '15일'처럼 적어 주세요."})
        return AIMessage(content=json.dumps({"requests": out, "uncertain": unclear}, ensure_ascii=False))


if __name__ == "__main__":
    L.set_llm(OfflineLLM())
    build().launch(server_name="127.0.0.1", server_port=int(os.getenv("DEMO_PORT", "7861")), **style())
