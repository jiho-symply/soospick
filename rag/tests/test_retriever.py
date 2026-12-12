import unittest
from rag import retrieve_knowledge, get_core_rules, format_context
from rag.retriever import load_knowledge, KnowledgeRetriever
from rag.evaluate import evaluate


class TestRetriever(unittest.TestCase):
    def test_unique_and_sources(self):
        rows=load_knowledge()
        self.assertEqual(len(rows),len({r['id'] for r in rows}))
        self.assertTrue(all(r['source'].startswith('https://') and r['section'] for r in rows))
    def test_hard_soft(self):
        mapping={r['id']:r['kind'] for r in load_knowledge()}
        for n in range(1,5): self.assertEqual(mapping[f'NRP-H{n}'],'hard')
        for n in range(1,8): self.assertEqual(mapping[f'NRP-S{n}'],'soft')
    def test_search_and_context(self):
        r=retrieve_knowledge('야간 근무 다음날 금지 전환',3)
        self.assertIn('NRP-H3',[h['id'] for h in r['hits']])
        self.assertIn('[NRP-H3]',format_context(r))
    def test_mode_filter(self):
        r=retrieve_knowledge('기존 근무표 재편성',100,mode='rostering')
        self.assertTrue(all(h['scope']!='rerostering' for h in r['hits']))
    def test_category_filter(self):
        r=retrieve_knowledge('배정 목적함수',100,category='optimization')
        self.assertTrue(all(h['category']=='optimization' for h in r['hits']))
    def test_no_hit(self):
        self.assertEqual(retrieve_knowledge('zzzxqwv fjpqzx')['status'],'no_evidence')
    def test_invalid(self):
        for args in [('',),('test',0),('test',False)]:
            with self.assertRaises(ValueError): retrieve_knowledge(*args)
    def test_core(self):
        core={r['id'] for r in get_core_rules('rostering')}
        self.assertTrue({f'NRP-H{n}' for n in range(1,5)}<=core)
        self.assertNotIn('NRRP-02',core)
        self.assertIn('NRRP-02',{r['id'] for r in get_core_rules('rerostering')})
    def test_repeatability(self):
        a=KnowledgeRetriever().retrieve('희망 휴무')
        b=KnowledgeRetriever().retrieve('희망 휴무')
        self.assertEqual(a['hits'],b['hits'])
    def test_eval(self):
        summary,rows=evaluate()
        self.assertEqual(len(rows),24)
        self.assertEqual(summary['supported_n'],21)
        self.assertTrue(0<=summary['evidence_recall_at_k']<=1)

if __name__=='__main__': unittest.main()
