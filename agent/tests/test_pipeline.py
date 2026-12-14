"""Offline tests of the agent pipeline (no API key, no network).

Run from the repository root:  python -m unittest agent.tests.test_pipeline -v
"""
from __future__ import annotations

import unittest

from bench.evaluator import evaluate_parsed_requests, evaluate_roster
from data import generate_scenario, get_observation, load_expectations, normalize_requests, resolve_requests

from agent import checks, llm
from agent.inrc2_model import build_model, decode, objective_of
from agent.pipeline import build_graph, initial_state, run_agent, to_result
from agent.spec import CHANGE_WEIGHT, ModelSpec, check_spec, default_spec
from agent.tests.fakes import RuleLLM
from solvers import solve

TL = 6.0        # short solver limit: these tests check contracts, not solution quality


def case_of(scenario, instance="inrc2_30n_28d", seed=42):
    case = generate_scenario(instance, scenario, seed)
    gold = load_expectations(case)
    expected2 = list(gold["initial_requests"]) + [r for e in case["events"]
                                                  for r in gold["events"][e["event_id"]]["requests"]]
    return case, gold, expected2


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.fake = RuleLLM()
        llm.set_llm(self.fake)

    def tearDown(self):
        llm.set_llm(None)

    def test_two_stage_benchmark_contract(self):
        case, gold, expected2 = case_of("compound_disruption")
        inst = case_inst = get_observation(case, "2027-02-01")["instance"]
        res1 = run_agent(get_observation(case, "2027-02-01"), None, TL)
        self.assertIn(res1.status, ("optimal", "feasible"), res1.message)
        ev1 = evaluate_roster(res1.roster, case_inst, expected_requests=gold["initial_requests"])
        self.assertTrue(ev1["valid"], ev1["hard_errors"])
        self.assertEqual(evaluate_parsed_requests(res1.parsed_requests, gold["initial_requests"])["exact_match_rate"], 1.0)
        self.assertEqual(self.fake.log.count("interpret"), 2)          # 32 requests -> 2 batches

        event_date = case["events"][0]["announced_on"]
        self.fake.log.clear()
        res2 = run_agent(get_observation(case, event_date, res1.roster), None, TL)
        self.assertIn(res2.status, ("optimal", "feasible"), res2.message)
        self.assertEqual(self.fake.log.count("interpret"), 1)          # only the new events
        parse2 = evaluate_parsed_requests(res2.parsed_requests, expected2)
        self.assertEqual(parse2["exact_match_rate"], 1.0)               # cumulative, as the bench scores it
        ev2 = evaluate_roster(res2.roster, inst, previous_roster=res1.roster, as_of=event_date,
                              expected_requests=expected2)
        self.assertTrue(ev2["valid"], ev2["hard_errors"])
        for name in ("rag_retrieve", "normalize_requests", "solve_roster", "validate_roster"):
            self.assertIn(name, res2.tool_calls)

    def test_shortage_stops_before_solving(self):
        case, _, _ = case_of("infeasible_shortage")
        res1 = run_agent(get_observation(case, "2027-02-01"), None, TL)
        res2 = run_agent(get_observation(case, case["events"][0]["announced_on"], res1.roster), None, TL)
        self.assertEqual(res2.status, "infeasible")
        self.assertIsNone(res2.roster)
        self.assertIn("HeadNurse", res2.message)
        self.assertNotIn("solve_roster", res2.tool_calls)

    def test_unclear_is_reinterpreted_in_bench(self):
        """The fault that makes the demo ask (see test_demo_asks_...) is re-interpreted here.

        run_agent has no checkpointer, so a clarify interrupt would end the run as an error.
        """
        case, gold, _ = case_of("single_sick")
        self.fake.faults = {"R002": 1}                       # "D" shift -> ambiguous (UNCLEAR)
        res = run_agent(get_observation(case, "2027-02-01"), None, TL)
        self.assertIn(res.status, ("optimal", "feasible"), res.message)
        self.assertGreaterEqual(res.retry_count, 1)
        self.assertEqual(evaluate_parsed_requests(res.parsed_requests, gold["initial_requests"])["exact_match_rate"], 1.0)

    def test_soft_request_dropped_after_limit(self):
        case, _, _ = case_of("single_sick")
        self.fake.faults = {"R002": 9}
        res = run_agent(get_observation(case, "2027-02-01"), None, TL, max_retries=0)
        self.assertIn(res.status, ("optimal", "feasible"), res.message)
        self.assertIn("R002", res.message)
        self.assertNotIn("R002", [r["request_id"] for r in res.parsed_requests])

    def test_hard_request_failure_is_an_error(self):
        case, _, _ = case_of("single_sick")
        res1 = run_agent(get_observation(case, "2027-02-01"), None, TL)
        self.fake.faults = {case["events"][0]["event_id"]: 9}
        res2 = run_agent(get_observation(case, case["events"][0]["announced_on"], res1.roster), None, TL)
        self.assertEqual(res2.status, "error")
        self.assertIsNone(res2.roster)

    def test_option_without_quote_is_rejected_then_fixed(self):
        case, _, _ = case_of("single_sick")
        self.fake.spec_override = {"options": {"fairness": {"target": "night", "weight": 10, "quote": "야간을 고르게"}}}
        res = run_agent(get_observation(case, "2027-02-01"), None, TL)
        self.assertIn(res.status, ("optimal", "feasible"), res.message)
        self.assertEqual(self.fake.log.count("compose"), 2)
        self.assertGreaterEqual(res.retry_count, 1)

    def test_no_rag_flag(self):
        case, _, _ = case_of("single_sick")
        res = run_agent(get_observation(case, "2027-02-01"), None, TL, use_rag=False)
        self.assertIn(res.status, ("optimal", "feasible"), res.message)
        self.assertNotIn("rag_retrieve", res.tool_calls)

    def test_demo_asks_and_waits_for_approval(self):
        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.types import Command
        case, _, _ = case_of("single_sick")
        app = build_graph(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t1"}, "recursion_limit": 60}
        self.fake.faults = {"R002": 1}                       # "D" shift -> ambiguous -> ask
        state = initial_state(get_observation(case, "2027-02-01"), mode="demo", use_rag=True,
                              max_retries=2, time_limit=TL)
        out = app.invoke(state, cfg)
        ask = out["__interrupt__"][0].value
        self.assertEqual(ask["type"], "clarify")
        self.assertIn("R002", ask["questions"])
        out = app.invoke(Command(resume={"R002": "나이트(Night)입니다."}), cfg)
        self.assertEqual(out["__interrupt__"][0].value["type"], "approve")
        out = app.invoke(Command(resume="승인"), cfg)
        self.assertIn(to_result(out, 0).status, ("optimal", "feasible"))
        self.assertIn("승인", out["message"])


class ModelTest(unittest.TestCase):
    def test_objective_matches_evaluator(self):
        """On valid rosters the model's objective equals the benchmark evaluator's cost.

        Two rosters per stage, both from CP-SAT (no Gurobi licence needed): the optimised one,
        and one solved with every weight at 0. The second breaks far more soft rules (about 9x the
        cost on this case), so many more cost rows are checked than an optimised roster triggers.
        """
        case, gold, expected2 = case_of("advance_notice")
        inst = get_observation(case, "2027-02-01")["instance"]

        def active_of(requests):
            return resolve_requests(normalize_requests(requests, {"instance": inst})["requests"])

        def build(problem, active, zero=False, **kw):
            spec = default_spec(inst, problem, active)
            if zero:
                spec.objective = {k: 0 for k in spec.objective}
            return build_model(inst, active, spec, realistic=False, **kw)

        def roster_of(built):
            res = solve(built.model, "cpsat", TL)
            self.assertIn(res.status, ("OPTIMAL", "FEASIBLE"))
            return decode(built, res.values)

        a1 = active_of(gold["initial_requests"])
        b1 = build("rostering", a1)
        r1 = roster_of(b1)
        for name, r in (("optimised", r1), ("unoptimised", roster_of(build("rostering", a1, zero=True)))):
            with self.subTest(stage=1, roster=name):
                ev = evaluate_roster(r, inst, expected_requests=gold["initial_requests"])
                self.assertTrue(ev["valid"], ev["hard_errors"])
                self.assertEqual(objective_of(b1, r), ev["soft_total"])

        kw = {"previous_roster": r1, "as_of": case["events"][0]["announced_on"]}
        a2 = active_of(expected2)
        b2 = build("rerostering", a2, **kw)
        for name, r in (("optimised", roster_of(b2)), ("unoptimised", roster_of(build("rerostering", a2, zero=True, **kw)))):
            with self.subTest(stage=2, roster=name):
                ev = evaluate_roster(r, inst, expected_requests=expected2, **kw)
                self.assertTrue(ev["valid"], ev["hard_errors"])
                self.assertEqual(objective_of(b2, r), ev["soft_total"] + CHANGE_WEIGHT * ev["changes_from_base"])

    def test_spec_rules(self):
        inst = get_observation(case_of("single_sick")[0], "2027-02-01")["instance"]
        active = [{"request_id": "E1", "kind": "unavailability", "nurse_id": "NU_8", "dates": ["2027-02-10"],
                   "shifts": ["Night"], "strength": "hard"}]
        good = default_spec(inst, "rerostering", active)
        self.assertEqual(check_spec(good, problem="rerostering", instance=inst, active=active, instructions=[]), [])
        bad = ModelSpec(**{**good.model_dump(), "hard": ["H1", "H2", "H3", "H4"]})
        self.assertTrue(check_spec(bad, problem="rerostering", instance=inst, active=active, instructions=[]))
        heavier = ModelSpec(**{**good.model_dump(), "objective": {**good.objective, "changes": 50},
                               "quotes": [{"key": "changes", "quote": "최대한 적게 바꿔"}]})
        self.assertTrue(check_spec(heavier, problem="rerostering", instance=inst, active=active, instructions=[]))
        self.assertEqual(check_spec(heavier, problem="rerostering", instance=inst, active=active,
                                    instructions=["기존 표는 최대한 적게 바꿔 주세요."]), [])

    def test_quote_may_cite_several_instructions(self):
        from agent.spec import Fairness
        inst = get_observation(case_of("single_sick")[0], "2027-02-01")["instance"]
        ins = ["주말 근무도 특정 간호사에게 몰리지 않게 고르게 나눠 주세요.", "나이트 근무가 한 사람에게 몰리지 않게 해 주세요."]

        def errors(quote):
            spec = default_spec(inst, "rostering", [])
            spec.options.fairness = Fairness(target="both", weight=10, quote=quote)
            return check_spec(spec, problem="rostering", instance=inst, active=[], instructions=ins)

        # the LLM copies the bullet list it was shown: one phrase per line, each verbatim
        self.assertEqual(errors(ins[0] + "\n- " + ins[1]), [])
        self.assertEqual(errors("나이트 근무가 한 사람에게 몰리지 않게"), [])
        self.assertTrue(errors(ins[0] + "\n- 나이트는 전부 간호사1에게"))     # one invented line
        self.assertTrue(errors("나눠 주세요. 나이트 근무가"))                   # spans two instructions

    def test_realistic_model_balanced(self):
        from demo.ward import build_ward
        inst, _ = build_ward({"책임": 2, "일반": 6, "보조": 2})
        self.assertIsNotNone(inst)
        spec = default_spec(inst, "rostering", [])
        built = build_model(inst, [], spec)
        res = solve(built.model, "cpsat", 10.0)
        self.assertIn(res.status, ("OPTIMAL", "FEASIBLE"))
        roster = decode(built, res.values)
        ev = evaluate_roster(roster, inst)
        self.assertTrue(ev["valid"], ev["hard_errors"])
        dates = built.dates
        by_nurse = {n["nurse_id"]: {} for n in inst["nurses"]}
        for row in roster:
            by_nurse[row["nurse_id"]][row["date"]] = row["shift"]
        max_consec_night = 0
        n_1off_ed = 0
        for n in inst["nurses"]:
            seq = [by_nurse[n["nurse_id"]][d] for d in dates]
            cur = 0
            for i, s in enumerate(seq):
                if s == "Night":
                    cur += 1
                    max_consec_night = max(max_consec_night, cur)
                else:
                    cur = 0
                if i >= 2 and seq[i - 2] == "Night" and seq[i - 1] == "OFF" and s in ("Early", "Day"):
                    n_1off_ed += 1
        self.assertLessEqual(max_consec_night, 3)
        self.assertEqual(n_1off_ed, 0)

    def test_soft_wish_droppable_without_draft(self):
        self.assertTrue(checks.droppable([], {"text": "2월 25일(목요일) Day만 되도록 피하고 싶어요. 희망 사항으로 남깁니다."}))
        self.assertFalse(checks.droppable([], {"text": "5일 주간 근무는 빼주세요."}))
        self.assertFalse(checks.droppable([], {"text": "10일 병가로 출근이 어렵습니다."}))


if __name__ == "__main__":
    unittest.main()
