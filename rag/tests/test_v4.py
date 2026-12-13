import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from rag.evaluate_v4 import policy_result, read_cases, retrieval_rows
from rag.retriever import load_knowledge
from rag.policies import PolicyIndex, format_policy_context, retrieve_policy


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = PolicyIndex()
        cls.cases = {c["id"]: c for c in read_cases()}

    def retrieve(self, case_id):
        return policy_result(self.index, self.cases[case_id], 1, "scoped")

    def test_policy_cases_keep_scope_and_temporal_gate(self):
        rows = list(retrieval_rows(
            [r for r in self.cases.values() if r["track"] == "policy"], self.index))
        scoped = [r for r in rows if r["condition"] == "scoped"]
        self.assertTrue(all(r["inadmissible"] == 0 for r in scoped))
        self.assertTrue(all(r["all_evidence"] == 1 for r in scoped if r["recall"] is not None))
        self.assertEqual(self.retrieve("POL01")["hits"][0]["revision"], 1)
        self.assertEqual(self.retrieve("POL02")["hits"][0]["revision"], 2)
        self.assertEqual(self.retrieve("POL03")["hits"][0]["revision"], 2)
        self.assertEqual(self.retrieve("POL04")["status"], "no_evidence")
        self.assertEqual(self.retrieve("POL05")["hits"][0]["revision"], 3)
        self.assertEqual(self.retrieve("POL06")["hits"][0]["hospital_id"], "DURI")

    def test_overlapping_revisions_fail_closed(self):
        index = PolicyIndex()
        index.rows[0]["effective_until"] = "2027-02-16"
        case = self.cases["POL02"]
        result = policy_result(index, case, 1, "scoped")
        self.assertEqual(result["reason"], "overlapping_approved_revisions")
        self.assertFalse(result["hits"])
        self.assertNotIn("최대 3칸", format_policy_context(result))

    def test_snapshot_and_public_interface(self):
        result = retrieve_policy("바꿀 수 있는 칸", hospital_id="HANA", rule_key="change_cap",
                                 observed_on="2027-02-18", applies_on="2027-02-18")
        self.assertEqual(self.index.snapshot_sha256, result["snapshot_sha256"])
        self.assertIn("[HANA-change_cap-r2]", format_policy_context(result))
        hit = result["hits"][0]
        self.assertEqual(hit["source"]["kind"], "synthetic")
        self.assertEqual(hit["source"]["record_id"], hit["id"])
        self.assertEqual(hit["source"]["clause_sha256"],
                         hashlib.sha256(hit["text"].encode("utf-8")).hexdigest())
        self.assertIn("HANA-ROSTER | rag/synthetic_policies.json", format_policy_context(result))
        self.assertNotIn("HANA-change_cap-r4", format_policy_context(result))

    def test_atomic_catalog_update_switches_snapshot(self):
        with TemporaryDirectory() as directory:
            file = Path(directory) / "catalog.json"
            rows = self.index.rows
            file.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
            args = {"hospital_id":"HANA", "rule_key":"change_cap", "observed_on":"2027-02-25",
                    "applies_on":"2027-02-25"}
            with patch("rag.policies.CATALOG", file):
                first = retrieve_policy("바꿀 칸", **args)
                active = next(r for r in rows if r["id"]=="HANA-change_cap-r3")
                changed = [r | {"effective_until":"2027-02-25"} if r is active else r for r in rows]
                changed.append(active | {"id":"HANA-change_cap-r5", "revision":5,
                                         "published_on":"2027-02-25", "effective_from":"2027-02-25",
                                         "text":"재편성할 때 최대 5칸까지 바꿀 수 있다."})
                next_file = file.with_suffix(".next")
                next_file.write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
                next_file.replace(file)
                second = retrieve_policy("바꿀 칸", **args)
            self.assertNotEqual(first["snapshot_sha256"], second["snapshot_sha256"])
            self.assertEqual((first["hits"][0]["revision"], second["hits"][0]["revision"]),(3,5))
            self.assertIn("최대 5칸", second["hits"][0]["text"])

    def test_policy_records_are_outside_default_retrieval(self):
        general_ids = {row["id"] for row in load_knowledge()}
        policy_ids = {row["id"] for row in self.index.rows}
        self.assertFalse(general_ids & policy_ids)


class TemporaryStaffingPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = PolicyIndex()
        cls.cases = {c["id"]: c for c in read_cases()}
        cls.exception = next(row for row in cls.index.rows
                             if row["id"] == "HANA-night_head_nurse_minimum-r2")

    def test_temporary_rule_only_changes_two_days_after_publication(self):
        expected = (1, 2, 2, 1, 1, 2, 2, 1, None, None)
        for number, minimum in enumerate(expected, 15):
            case = self.cases[f"POL{number}"]
            with self.subTest(case=case["id"]):
                result = policy_result(self.index, case, 3, "scoped")
                self.assertEqual([hit["id"] for hit in result["hits"]], case["evidence"])
                context = format_policy_context(result)
                if minimum is None:
                    self.assertEqual(result["reason"], "no_eligible_revision")
                    self.assertNotIn("최소 ", context)
                else:
                    self.assertEqual(result["hits"][0]["minimum"], minimum)
                    self.assertIn(f"최소 {minimum}명", context)
                    if minimum == 2:
                        self.assertIn("temporarily overrides HANA-night_head_nurse_minimum-r1", context)

    def test_catalog_update_applies_exception_to_same_query_and_dates(self):
        case = self.cases["POL20"]
        scope = {key: case[key] for key in ("hospital_id", "rule_key", "observed_on", "applies_on")}
        with TemporaryDirectory() as directory:
            live = Path(directory) / "staffing.json"
            next_file = live.with_suffix(".next")
            before = [row for row in self.index.rows if row["id"] != self.exception["id"]]
            live.write_text(json.dumps(before, ensure_ascii=False), encoding="utf-8")
            next_file.write_text(json.dumps(self.index.rows, ensure_ascii=False), encoding="utf-8")
            with patch("rag.policies.CATALOG", live):
                prior = retrieve_policy(case["query"], **scope)
                next_file.replace(live)
                published = retrieve_policy(case["query"], **scope)
            self.assertNotEqual(prior["snapshot_sha256"], published["snapshot_sha256"])
            self.assertEqual(prior["hits"][0]["minimum"], 1)
            self.assertEqual(published["hits"][0]["minimum"], 2)

    def test_conflicting_approved_exceptions_ask_for_clarification(self):
        other = self.exception | {"id": "HANA-staffing-extra", "revision": 99}
        rows = [*self.index.rows, other]
        index = PolicyIndex(json.dumps(rows, ensure_ascii=False).encode())
        result = policy_result(index, self.cases["POL16"], 1, "scoped")
        self.assertEqual(result["status"], "needs_clarification")
        self.assertFalse(result["hits"])

    def test_exception_and_numeric_value_are_validated_at_load(self):
        for invalid in ({"minimum": 20}, {"minimum": True}, {"effective_until": None},
                        {"overrides": "DURI-night_head_nurse_minimum-r1"},
                        {"overrides": "HANA-night_head_nurse_minimum-r3"}):
            with self.subTest(invalid=invalid):
                rows = [row | invalid if row["id"] == self.exception["id"] else row
                        for row in self.index.rows]
                with self.assertRaises(ValueError):
                    PolicyIndex(json.dumps(rows, ensure_ascii=False).encode())


class RequestRetrievalTests(unittest.TestCase):
    def test_request_labels_are_knowledge_ids(self):
        cases = [case for case in read_cases() if case["track"] == "request"]
        ids = {row["id"] for row in load_knowledge()}
        self.assertTrue(all(case["evidence"] and set(case["evidence"]) <= ids for case in cases))
        self.assertTrue(all("expected" not in case for case in cases))
        rows = list(retrieval_rows(cases, PolicyIndex()))
        by_k = {k: [r for r in rows if r["condition"] == "interpret_top_k" and r["k"] == k]
                for k in (5, 8)}
        self.assertEqual(len(by_k[5]), len(cases))
        self.assertEqual(len(by_k[8]), len(cases))
        self.assertTrue(all(r["context_chars"] > 0 for r in by_k[5]))
