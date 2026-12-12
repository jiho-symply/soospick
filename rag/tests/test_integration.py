import json
import unittest
from rag import build_modeling_context
from rag.retriever import load_knowledge


class TestIntegration(unittest.TestCase):
    def test_multi_query_context(self):
        r = build_modeling_context(['승인 병가로 근무 불가', '기존 근무표 변경 최소화'], mode='rerostering')
        self.assertEqual(len(r['traces']), 2)
        self.assertEqual(r['method'], 'sparse')
        self.assertEqual(r['top_k_per_query'], 10)
        self.assertEqual(r['evidence_sufficiency'], 'not_assessed')
        self.assertIn('NRRP-01', r['retrieved_ids'])
        self.assertIn('NRRP-02', r['core_ids'])
        self.assertIn('OPT-05', r['retrieved_ids'])
        self.assertEqual(len(r['context_ids']), len(set(r['context_ids'])))
        for i in r['context_ids']:
            self.assertEqual(r['context'].count('['+i+']'), 1)
        json.dumps(r, ensure_ascii=False)

    def test_no_evidence_does_not_hide_core(self):
        r = build_modeling_context('zzzxqwv fjpqzx', mode='rostering')
        self.assertEqual(r['status'], 'no_evidence')
        self.assertEqual(r['missing_queries'], ['zzzxqwv fjpqzx'])
        self.assertEqual(r['retrieved_ids'], [])
        self.assertIn('[NRP-H1]', r['context'])
        self.assertNotIn('NRRP-02', r['context_ids'])
        self.assertEqual(r['evidence_sufficiency'], 'not_assessed')

    def test_partial_missing_and_duplicate(self):
        r = build_modeling_context(['희망 휴무', ' 희망 휴무 ', 'zzzxqwv fjpqzx'], mode='rostering')
        self.assertEqual(len(r['traces']), 2)
        self.assertEqual(r['missing_queries'], ['zzzxqwv fjpqzx'])
        self.assertEqual(r['status'], 'candidates')
        self.assertEqual(r['evidence_sufficiency'], 'not_assessed')
        rows = {x['id']: x for x in load_knowledge()}
        self.assertTrue(all(rows[i]['scope'] in ('both', 'rostering') for i in r['context_ids']))

    def test_invalid_queries(self):
        for q in (None, [], '', ['ok', '  '], [1]):
            with self.assertRaises(ValueError):
                build_modeling_context(q, mode='both')
        with self.assertRaises(ValueError):
            build_modeling_context('test', mode='invalid')
