"""Unit tests for bench evaluator, CP-SAT/Gurobi oracle, NL4OPT scoring, and RAG grounding."""

from __future__ import annotations

import copy
import unittest

from bench.baselines import run_greedy
from bench.evaluator import evaluate_parsed_requests, evaluate_roster
from bench.nl4opt_bench import score_extraction_prf1, score_field_accuracy, score_model_spec
from bench.oracle_cpsat import solve_gold_answer, solve_inrc2_oracle
from bench.rag_bench import run_level_c_v4_policies, score_agent_grounding
from data import generate_scenario, get_observation, load_expectations, load_instance
from data.modeling import build_modeling_answer


class BenchUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance("inrc2_30n_28d")
        cls.case_sick = generate_scenario("inrc2_30n_28d", "single_sick", seed=42)
        cls.gold_sick = load_expectations(cls.case_sick)
        cls.obs1 = get_observation(cls.case_sick, cls.instance["start_date"])
        cls.oracle_s1 = solve_inrc2_oracle(
            cls.instance,
            requests=cls.gold_sick["initial_requests"],
            solver_name="cpsat",
            time_limit_sec=15.0,
        )

    def test_evaluate_parsed_requests_metrics(self) -> None:
        init_gold = self.gold_sick["initial_requests"]
        res_exact = evaluate_parsed_requests(copy.deepcopy(init_gold), init_gold)
        self.assertEqual(res_exact["exact_match_rate"], 1.0)
        self.assertEqual(res_exact["missing_ids"], [])
        self.assertEqual(res_exact["extra_ids"], [])

        partial = [copy.deepcopy(r) for r in init_gold if r.get("kind") != "planning_instruction"][:-1]
        partial[0]["dates"] = ["2027-02-28"]
        res_partial = evaluate_parsed_requests(partial, init_gold)
        self.assertLess(res_partial["exact_match_rate"], 1.0)
        self.assertEqual(len(res_partial["missing_ids"]), 1)

    def test_evaluate_roster_and_oracle_cpsat(self) -> None:
        self.assertIn(self.oracle_s1.status, {"optimal", "feasible"})
        self.assertIsNotNone(self.oracle_s1.roster)

        gold_ans1 = build_modeling_answer("inrc2_30n_28d")
        ev = evaluate_roster(
            self.oracle_s1.roster,
            self.instance,
            expected_requests=self.gold_sick["initial_requests"],
            gold_answer=gold_ans1,
        )
        self.assertTrue(ev["valid"])
        self.assertTrue(ev["gold_valid"])
        self.assertTrue(ev["evaluator_matches_gold"])
        self.assertEqual(ev["hard_error_count"], 0)
        self.assertLess(ev["soft_total"], 5000)

        mutated = copy.deepcopy(self.oracle_s1.roster)
        assert mutated is not None
        mutated[0]["shift"] = "OFF" if mutated[0]["shift"] != "OFF" else "Day"
        mutated[0]["skill"] = None if mutated[0]["shift"] == "OFF" else self.instance["nurses"][0]["skills"][0]
        ev_frozen = evaluate_roster(
            mutated,
            self.instance,
            previous_roster=self.oracle_s1.roster,
            as_of=self.case_sick["events"][0]["announced_on"],
            expected_requests=self.gold_sick["initial_requests"],
        )
        self.assertFalse(ev_frozen["valid"])
        self.assertGreater(ev_frozen["hard_error_count"], 0)

    def test_oracle_and_greedy_stage2_smoke(self) -> None:
        ev_date = self.case_sick["events"][0]["announced_on"]
        obs2 = get_observation(self.case_sick, ev_date, self.oracle_s1.roster)
        event_only = list(self.gold_sick["events"][self.case_sick["events"][0]["event_id"]]["requests"])
        expected_so_far = list(self.gold_sick["initial_requests"]) + event_only
        gold_ans2 = build_modeling_answer(
            "inrc2_30n_28d",
            additional_requests=event_only,
            previous_roster=self.oracle_s1.roster,
            as_of=ev_date,
        )
        oracle_s2 = solve_gold_answer(gold_ans2, solver_name="cpsat", time_limit_sec=15.0)
        ev2 = evaluate_roster(
            oracle_s2.roster,
            self.instance,
            previous_roster=self.oracle_s1.roster,
            as_of=ev_date,
            expected_requests=expected_so_far,
            gold_answer=gold_ans2,
        )
        self.assertTrue(ev2["valid"])
        self.assertTrue(ev2["gold_valid"])
        self.assertTrue(ev2["evaluator_matches_gold"])
        self.assertGreaterEqual(ev2["changes_from_base"], 0)

        greedy_s1 = run_greedy(self.obs1)
        self.assertIsNotNone(greedy_s1.roster)
        self.assertEqual(len(greedy_s1.roster or []), len(self.instance["nurses"]) * 28)

        case_inf = generate_scenario("inrc2_30n_28d", "infeasible_shortage", seed=42)
        gold_inf = load_expectations(case_inf)
        inf_date = case_inf["events"][0]["announced_on"]
        exp_inf = list(gold_inf["initial_requests"])
        for ev_item in case_inf["events"]:
            exp_inf.extend(gold_inf["events"][ev_item["event_id"]]["requests"])
        obs_inf = get_observation(case_inf, inf_date, self.oracle_s1.roster)
        res_inf = solve_inrc2_oracle(
            obs_inf["instance"],
            requests=exp_inf,
            previous_roster=self.oracle_s1.roster,
            as_of=inf_date,
            solver_name="cpsat",
            time_limit_sec=15.0,
        )
        self.assertEqual(res_inf.status, "infeasible")

    def test_nl4opt_scoring_helpers(self) -> None:
        gold = [
            {
                "request_id": "E001",
                "kind": "unavailability",
                "nurse_id": "NU_10",
                "dates": ["2027-02-13"],
                "shifts": ["Early", "Day", "Late", "Night"],
                "strength": "hard",
            }
        ]
        prf = score_extraction_prf1(copy.deepcopy(gold), gold)
        self.assertEqual(prf["f1"], 1.0)
        f_exact = score_field_accuracy(copy.deepcopy(gold), gold)
        self.assertEqual(f_exact, {"kind_acc": 1.0, "dates_acc": 1.0, "shifts_acc": 1.0, "strength_acc": 1.0})
        wrong_shift = copy.deepcopy(gold)
        wrong_shift[0]["shifts"] = ["Day"]
        f_wrong = score_field_accuracy(wrong_shift, gold)
        self.assertEqual(f_wrong["dates_acc"], 1.0)
        self.assertEqual(f_wrong["shifts_acc"], 0.0)

        spec = {
            "problem": "rerostering",
            "hard": ["H1", "H2", "H3", "H4", "UNAVAILABILITY", "FREEZE_PAST"],
            "objective": {
                "optimal_coverage": 30,
                "consecutive_same_shift": 15,
                "consecutive_work": 30,
                "consecutive_off": 30,
                "preferences": 10,
                "complete_weekends": 30,
                "total_assignments": 20,
                "working_weekends": 30,
                "changes": 5,
            },
            "options": {"change_cap": {"value": 8, "quote": "바뀌는 칸은 8칸 이내"}},
            "quotes": [],
        }
        exp_spec = {
            "problem": "rerostering",
            "required_hard": ["H1", "H2", "H3", "H4", "UNAVAILABILITY", "FREEZE_PAST"],
            "expect_change_cap": 8,
            "expect_fairness": None,
            "expect_weight_overrides": {},
        }
        ms = score_model_spec(
            spec,
            exp_spec,
            self.instance,
            ["오늘 병가를 반영해 재편성하되 바뀌는 칸은 8칸 이내로 해 주세요."],
        )
        self.assertEqual(ms["problem_acc"], 1.0)
        self.assertEqual(ms["declaration_acc"], 1.0)
        self.assertEqual(ms["quote_grounding_rate"], 1.0)

    def test_rag_grounding_helpers(self) -> None:
        g = score_agent_grounding(
            knowledge_ids=["NRRP-01", "NRRP-07", "OPT-01"],
            cited_evidence=["NRRP-01", "FAKE-99"],
            gold_chunks={"NRRP-01", "NRRP-07"},
            core_ids={"OPT-01"},
        )
        self.assertEqual(g["scenario_context_recall"], 1.0)
        self.assertEqual(g["core_rule_coverage"], 1.0)
        self.assertEqual(g["citation_faithfulness"], 0.5)
        self.assertEqual(g["citation_hallucination_rate"], 0.5)

    def test_rag_level_c_v4_policies(self) -> None:
        df_v4, df_cov = run_level_c_v4_policies()
        self.assertFalse(df_v4.empty)
        scoped_k1 = df_v4[(df_v4["track"] == "policy") & (df_v4["condition"] == "scoped") & (df_v4["k"] == 1)]
        self.assertFalse(scoped_k1.empty)
        self.assertEqual(float(scoped_k1.iloc[0]["inadmissible"]), 0.0)
        if df_cov.empty:
            self.skipTest("scipy not installed; skipping policy coverage replay check")
        self.assertEqual(len(df_cov), 4)
        statuses = [str(s).lower() for s in df_cov["solver_status"]]
        self.assertIn("infeasible", statuses)
        self.assertIn("feasible", statuses)


if __name__ == "__main__":
    unittest.main()
