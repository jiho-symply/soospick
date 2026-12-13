"""Regression cases for the interactive pipeline. No network or API key needed."""
from __future__ import annotations

import json
import os
import unittest
from copy import deepcopy
from unittest.mock import patch

from langchain_core.messages import AIMessage

from agent import checks, llm, pipeline
from agent.compose import tool_call_of
from agent.interpret import interpret, parse
from demo import custom_tab as ui
from demo.offline import OfflineLLM


class ScriptedLLM(OfflineLLM):
    replies: list = []
    inputs: list = []

    def _interpret(self, human):
        self.inputs.append(human)
        reply = self.replies.pop(0)
        return AIMessage(content=reply if isinstance(reply, str) else json.dumps(reply))


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inst, cls.note = ui.build_ward(ui.DEFAULT)

    def setUp(self):
        self.s = ui.new_session(self.inst, self.note)
        self.history = []
        llm.set_llm(OfflineLLM())
        self.addCleanup(llm.set_llm, None)
        self.addCleanup(ui._discard_thread, self.s)

    def drive(self, events):
        last = list(events)[-1]
        self.history = last[0]

    def send(self, message, speaker="head_nurse"):
        if (self.s.get("waiting") or {}).get("type") == "clarify":
            self.drive(ui.on_reply(message, self.history, self.s))
        else:
            self.drive(ui.on_ask(message, self.history, self.s, speaker))

    def start(self, solver="cpsat"):
        self.drive(ui.on_run(self.history, self.s, "2027-02-08", solver, 3, False))

    def decide(self, decision):
        self.drive(ui.on_decide(decision)(self.history, self.s))

    def test_two_questions_one_resume_then_replan(self):
        self.send("가능하면 그날 쉬고 싶어요.", "N3")
        self.send("가능하면 나이트 빼 주세요.", "N4")
        self.start()
        self.assertIn("간호사3", self.history[-1]["content"])
        self.send("  ")
        self.assertFalse(self.s["answers"])
        self.send("15일")
        self.assertIn("간호사4", self.history[-1]["content"])
        self.assertEqual(self.s["answers"], {"U001": "15일"})
        self.send("17일")
        self.assertEqual(self.s["waiting"]["type"], "approve")
        self.assertEqual([(r["nurse_id"], r["dates"]) for r in self.s["values"]["active"]],
                         [("N3", ["2027-02-15"]), ("N4", ["2027-02-17"])])
        self.decide(True)
        self.assertEqual(len(self.s["versions"]), 1)
        self.send("3일 D 근무는 가능하면 빼 주세요.", "N5")
        self.start()
        self.assertIn("Early", self.history[-1]["content"])
        self.send("데이")
        self.assertIn("기준일 전", self.history[-1]["content"])
        self.send("12일")
        self.assertEqual(self.s["waiting"]["type"], "approve")
        self.assertEqual(len(self.s["values"]["new_records"]), 1)
        self.assertEqual(self.s["values"]["active"][-1]["shifts"], ["Day"])
        self.assertEqual(self.s["values"]["active"][-1]["dates"], ["2027-02-12"])
        self.decide(False)
        self.assertEqual(len(self.s["versions"]), 1)
        self.assertEqual(len(self.s["pending"]), 1)
        self.assertIn("데이 → 12일", ui.queue_rows(self.s)[0][-1])
        self.assertEqual(len(self.s["memory"]), 2)

    def test_history_survives_invalid_json_and_second_question(self):
        def ask(question):
            return {"uncertain": [{"request_id": "U001", "question": question}]}

        model = ScriptedLLM(replies=[ask("누구인가요?"), "oops", ask("며칠인가요?"),
                                     {"requests": [{"request_id": "U001", "kind": "preference",
                                                    "nurse_id": "N5", "dates": [12], "shifts": ["Night"],
                                                    "strength": "soft"}]}])
        llm.set_llm(model)
        self.send("가능하면 나이트를 피하고 싶어요.")
        self.start()
        self.send("간호사5입니다.")
        self.assertIn("며칠", self.history[-1]["content"])
        self.send("12일입니다.")
        self.assertEqual(self.s["waiting"]["type"], "approve")
        self.assertIn("출력 JSON 오류", model.inputs[2])
        for answer in ("간호사5입니다.", "12일입니다."):
            self.assertIn(answer, model.inputs[-1])
            self.assertIn(answer, self.s["values"]["instructions"])

    def test_limit_restores_editable_queue_and_preserves_session_isolation(self):
        other = deepcopy(self.s)
        self.send("15일 주간은 가능하면 피하고 싶어요.", "N3")
        with patch.dict(os.environ, SOLVER="cpsat"):
            self.start("gurobi")
            self.assertEqual(os.getenv("SOLVER"), "cpsat")
        self.send("모름")
        self.send("모름")
        self.assertIsNone(self.s["waiting"])
        self.assertIn("상한", self.history[-1]["content"])
        self.assertFalse(self.s["extras"])
        self.assertEqual(len(self.s["pending"]), 1)
        self.assertFalse(other["pending"])
        self.assertNotIn(self.s["thread"], ui.APP.checkpointer.storage)
        self.assertNotIn("solve_roster", self.s["values"]["tool_calls"])

    def test_invalid_soft_request_cannot_disappear_in_demo(self):
        invalid = {"request_id": "U001", "kind": "preference", "dates": [8], "shifts": ["Night"],
                   "strength": "hard"}
        llm.set_llm(ScriptedLLM(replies=[{"requests": [invalid]}] * 3))
        self.send("가능하면 8일 나이트 빼 주세요.", "N3")
        self.start()
        self.assertEqual(self.s["values"]["status"], "error")
        self.assertFalse(self.s["memory"])
        self.assertEqual(len(self.s["pending"]), 1)
        self.assertNotIn("solve_roster", self.s["values"]["tool_calls"])

    def test_question_only_and_malformed_outputs(self):
        self.assertEqual(parse('{"uncertain":{"request_id":"U001","question":"언제?"}}')["requests"], [])
        for text in ('{"requests":[],"uncertain":42}', '{"requests":["bad"]}', '{"uncertain":[]}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse(text)
        for args in ("bad", {"spec": ["bad"]}, None):
            call = {"name": "solve_roster", "args": args}
            result = pipeline.check_model({"tool_call": call, "attempts": {}, "observation": {"instance": self.inst}})
            self.assertEqual(result["code"], "INVALID")
        call = {"name": "solve_roster", "args": {}, "id": "call1"}
        self.assertIsNone(tool_call_of(AIMessage(content="", tool_calls=[call, dict(call, id="call2")])))

    def test_batches_cannot_answer_for_each_other(self):
        raws = [{"request_id": rid, "text": "쉬고 싶어요.", "speaker": {"role": "nurse", "nurse_id": "N4"},
                 "received_on": "2027-02-01"} for rid in ("U001", "U002")]
        model = ScriptedLLM(replies=[
            {"uncertain": [{"request_id": "U002", "question": "잘못된 질문"}],
             "requests": [{"request_id": "U001", "kind": []}]},
            {"uncertain": [{"request_id": "U002-2", "question": "언제인가요?"}]},
        ])
        with patch.dict(os.environ, AGENT_BATCH="1", AGENT_CONCURRENCY="1"):
            result = interpret(model, raws, self.inst, "", {})
        self.assertEqual(result["uncertain"], {"U002": "언제인가요?"})
        self.assertIn("U001", result["failed"])
        self.assertIsNone(checks.base_id("U001-other", {"U001"}))

    def test_ambiguous_shifts_and_clear_forms(self):
        for text in ["8일 D근무", "8일 E는 피하고 싶어요.", "8일 주간 근무"]:
            self.assertTrue(checks.demo_ambiguity({"text": text}))
        for text in ["8일 Day", "8일 Early", "일주간", "2주간", "15일은 그날 하루 쉬고 싶어요."]:
            self.assertIsNone(checks.demo_ambiguity({"text": text}))

    def test_large_shortage_skips_slot_expansion(self):
        request = {"kind": "coverage_change", "request_id": "U001", "dates": ["2027-02-04"],
                   "shifts": ["Night"], "skill": "Nurse", "delta": 10**9}
        def bounded_range(*args):
            self.assertLess(max(args), 10000)
            return range(*args)

        with patch.object(checks, "range", bounded_range, create=True):
            shortage = checks.check_shortage(self.inst, [request], as_of=None, previous_roster=None)
        self.assertGreaterEqual(shortage[0]["required_total"], 10**9)
