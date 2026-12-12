import hashlib
from pathlib import Path
import unittest

from data import load_instance, normalize_requests, resolve_requests, validate_roster
from rag import build_modeling_context, get_core_rules, retrieve_knowledge
from rag.evaluate_v3 import evidence_metrics, full_context_rows, load_questions
from rag.retriever import KnowledgeRetriever, load_knowledge


RAG = Path(__file__).resolve().parents[1]


class TestV3Knowledge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.instance = load_instance("inrc2_30n_28d")

    def test_original_labels_preserved_and_review_labels_eligible(self):
        index = KnowledgeRetriever()
        old_file = RAG / "test_queries.json"
        self.assertEqual(hashlib.sha256(old_file.read_bytes().replace(b"\r\n", b"\n")).hexdigest(), "56dc6c5627934afe75cec3f43baa51713a9a7be835b53e3047ddf1187353d199")
        old = load_questions(old_file, index)
        review = load_questions(RAG / "evaluation_queries_v3.json", index)
        self.assertEqual(len(old), 24)
        self.assertEqual(len(review), 30)
        self.assertFalse({q["id"] for q in old} & {q["id"] for q in review})

    def test_category_and_policy_are_visible_without_expanding_core(self):
        hits = retrieve_knowledge("간호사 합성 이름과 원본 ID", category="request_interpretation")
        self.assertTrue(hits["hits"])
        self.assertTrue(all(row["category"] == "request_interpretation" for row in hits["hits"]))
        rows = {row["id"]: row for row in load_knowledge()}
        self.assertGreater(len(rows), 28)
        self.assertEqual({rows[f"NRP-S{i}"]["policy"] for i in range(1, 8)}, {"inrc2_original"})
        core = get_core_rules("rerostering")
        self.assertEqual(len(core), 10)
        self.assertTrue(all(rule["policy"] == "project_inrc2" for rule in core))
        context = build_modeling_context(["IIS"], mode="both", top_k=3)["context"]
        self.assertIn("optional reference; confirm implementation", context)

    def test_objective_weight_mapping_and_h0(self):
        expected = {
            "optimal_coverage": 30, "consecutive_same_shift": 15, "consecutive_work": 30,
            "consecutive_off": 30, "preferences": 10, "complete_weekends": 30,
            "total_assignments": 20, "working_weekends": 30,
        }
        rows = {row["id"]: row for row in load_knowledge()}
        for instance_id in ("inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"):
            instance = load_instance(instance_id)
            self.assertEqual(instance["source_objective"]["weights"], expected)
            for key, value in expected.items():
                self.assertIn(f"{key}={value}", rows["NRP-OBJ"]["text"])
            self.assertTrue(all(
                r["total_assignments"] == r["total_working_weekends"] == 0
                for r in instance["history"]
            ))

    def test_per_message_dates_and_partial_unavailability(self):
        nurse = self.instance["nurses"][0]
        request = {
            "request_id": "test-off", "kind": "unavailability", "nurse_id": nurse["name"],
            "dates": ["내일"], "shifts": ["나이트"], "strength": "hard",
        }
        result = normalize_requests([request], {
            "instance": self.instance, "received_on": "2027-02-10", "as_of": "2027-02-12",
        })
        self.assertEqual(result["status"], "ok")
        record = result["requests"][0]
        self.assertEqual(record["nurse_id"], nurse["nurse_id"])
        self.assertEqual(record["dates"], ["2027-02-11"])
        self.assertEqual(record["shifts"], ["Night"])
        result = normalize_requests([request | {"shifts": ["D"]}], {
            "instance": self.instance, "received_on": "2027-02-10",
        })
        self.assertEqual(result["status"], "needs_clarification")

    def test_replacement_uses_new_active_id(self):
        original = {"request_id": "old", "kind": "preference", "nurse_id": "A"}
        replacement = {"request_id": "edit", "kind": "replace", "target_request_id": "old",
                       "replacement": original | {"kind": "unavailability"}}
        active = resolve_requests([original, replacement])
        self.assertEqual([r["request_id"] for r in active], ["edit"])
        cancel = {"request_id": "remove", "kind": "cancel", "target_request_id": "edit"}
        self.assertEqual(resolve_requests([original, replacement, cancel]), [])
        with self.assertRaises(ValueError):
            resolve_requests([original, replacement, cancel | {"target_request_id": "old"}])

    def test_coverage_delta_alters_hard_minimum_and_not_instance_target(self):
        nurse = self.instance["nurses"][0]["nurse_id"]
        day = self.instance["start_date"]
        skill = self.instance["nurses"][0]["skills"][0]
        instance = self.instance | {
            "end_date": day, "nurses": [self.instance["nurses"][0]],
            "coverage": [{"date": day, "shift": "Night", "skill": skill,
                          "minimum": 0, "target": 2}],
        }
        roster = [{"nurse_id": nurse, "date": day, "shift": "OFF", "skill": None}]
        self.assertTrue(validate_roster(roster, instance)["valid"])
        demand = {"request_id": "demand", "kind": "coverage_change", "dates": [day],
                  "shifts": ["Night"], "skill": skill, "delta": 1}
        report = validate_roster(roster, instance, requests=[demand])
        self.assertEqual(report["errors"][0]["code"], "understaffed")
        self.assertEqual(report["errors"][0]["required"], 1)
        self.assertEqual(instance["coverage"][0]["target"], 2)


class TestV3Evaluation(unittest.TestCase):
    def test_metrics_distinguish_first_hit_and_all_required(self):
        scores = evidence_metrics(["X", "A"], {"A", "B"}, denominator=5)
        self.assertEqual(scores, {"hit": 1, "recall": .5, "rr": .5,
                                  "precision": .2, "all_required": 0})
        self.assertIsNone(evidence_metrics(["A"], set(), denominator=5)["precision"])

    def test_full_context_dedup_and_no_candidate_metric_not_applicable(self):
        index = KnowledgeRetriever()
        questions = [{"id": "example", "mode": "rostering", "gold": ["NRP-H2"]}]
        row = next(full_context_rows(index, questions))
        expected = [r["id"] for r in index.rows if r["scope"] in ("both", "rostering")]
        self.assertEqual(set(row["ids"].split("|")), set(expected))
        self.assertEqual(row["chunk_count"], len(expected))
        self.assertEqual(row["all_required"], 1)
        self.assertIsNone(row["no_candidates"])
