"""Unit tests for bench evaluator, oracle, and baselines."""

from __future__ import annotations

import copy
import unittest

from bench.baselines import run_greedy
from bench.evaluator import evaluate_parsed_requests, evaluate_roster
from bench.oracle_gurobi import solve_inrc2_gurobi
from data import generate_scenario, get_observation, load_expectations, load_instance


class BenchUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.instance = load_instance("inrc2_30n_28d")
        cls.case_sick = generate_scenario("inrc2_30n_28d", "single_sick", seed=42)
        cls.gold_sick = load_expectations(cls.case_sick)
        cls.obs1 = get_observation(cls.case_sick, cls.instance["start_date"])
        cls.oracle_s1 = solve_inrc2_gurobi(
            cls.instance,
            requests=cls.gold_sick["initial_requests"],
            time_limit_sec=15.0,
        )

    def test_evaluate_parsed_requests_metrics(self) -> None:
        init_gold = self.gold_sick["initial_requests"]
        # Exact copy should score 1.0 and ignore planning_instruction R000
        res_exact = evaluate_parsed_requests(copy.deepcopy(init_gold), init_gold)
        self.assertEqual(res_exact["exact_match_rate"], 1.0)
        self.assertEqual(res_exact["missing_ids"], [])
        self.assertEqual(res_exact["extra_ids"], [])

        # Missing one item + mutating one item
        partial = [copy.deepcopy(r) for r in init_gold if r.get("kind") != "planning_instruction"][:-1]
        partial[0]["dates"] = ["2027-02-28"]
        res_partial = evaluate_parsed_requests(partial, init_gold)
        self.assertLess(res_partial["exact_match_rate"], 1.0)
        self.assertEqual(len(res_partial["missing_ids"]), 1)

    def test_evaluate_roster_valid_and_detects_mutations(self) -> None:
        self.assertIn(self.oracle_s1.status, {"optimal", "feasible"})
        self.assertIsNotNone(self.oracle_s1.roster)

        ev = evaluate_roster(
            self.oracle_s1.roster,
            self.instance,
            expected_requests=self.gold_sick["initial_requests"],
        )
        self.assertTrue(ev["valid"])
        self.assertEqual(ev["hard_error_count"], 0)
        self.assertGreaterEqual(ev["soft_total"], 0)

        # Mutate day 0 (before event_date) and pass as reroster -> frozen_assignment_changed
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
        # Oracle single_sick Stage 2
        ev_date = self.case_sick["events"][0]["announced_on"]
        obs2 = get_observation(self.case_sick, ev_date, self.oracle_s1.roster)
        expected_so_far = list(self.gold_sick["initial_requests"]) + list(
            self.gold_sick["events"][self.case_sick["events"][0]["event_id"]]["requests"]
        )
        oracle_s2 = solve_inrc2_gurobi(
            obs2["instance"],
            requests=expected_so_far,
            previous_roster=self.oracle_s1.roster,
            as_of=ev_date,
            time_limit_sec=15.0,
        )
        ev2 = evaluate_roster(
            oracle_s2.roster,
            self.instance,
            previous_roster=self.oracle_s1.roster,
            as_of=ev_date,
            expected_requests=expected_so_far,
        )
        self.assertTrue(ev2["valid"])
        self.assertGreaterEqual(ev2["changes_from_base"], 0)

        # Greedy Stage 1 runs cleanly and returns full-horizon roster
        greedy_s1 = run_greedy(self.obs1)
        self.assertIsNotNone(greedy_s1.roster)
        self.assertEqual(len(greedy_s1.roster or []), len(self.instance["nurses"]) * 28)

        # Oracle infeasible_shortage Stage 2
        case_inf = generate_scenario("inrc2_30n_28d", "infeasible_shortage", seed=42)
        gold_inf = load_expectations(case_inf)
        inf_date = case_inf["events"][0]["announced_on"]
        exp_inf = list(gold_inf["initial_requests"])
        for ev_item in case_inf["events"]:
            exp_inf.extend(gold_inf["events"][ev_item["event_id"]]["requests"])
        obs_inf = get_observation(case_inf, inf_date, self.oracle_s1.roster)
        res_inf = solve_inrc2_gurobi(
            obs_inf["instance"],
            requests=exp_inf,
            previous_roster=self.oracle_s1.roster,
            as_of=inf_date,
            time_limit_sec=15.0,
        )
        self.assertEqual(res_inf.status, "infeasible")


if __name__ == "__main__":
    unittest.main()
