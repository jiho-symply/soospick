"""Standalone retrieval-only development evaluation. No agent gold data used."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from .retriever import KnowledgeRetriever


def evaluate(method='sparse', k=5, query_file=None, min_score=None):
    path=Path(query_file) if query_file else Path(__file__).with_name('test_queries.json')
    queries=json.loads(path.read_text(encoding='utf-8'))
    index=KnowledgeRetriever(method)
    ids={r['id'] for r in index.rows}
    rows=[]
    for q in queries:
        gold=set(q['gold'])
        if not gold<=ids:
            raise ValueError(f'Unknown gold ID in {q["id"]}')
        result=index.retrieve(q['query'],k,mode=q['mode'],min_score=min_score)
        found=[h['id'] for h in result['hits']]
        positions=[i+1 for i,r in enumerate(found) if r in gold]
        rows.append({'id':q['id'],'query':q['query'],'gold':'|'.join(q['gold']),'retrieved':'|'.join(found),
                     'hit':int(bool(positions)) if gold else None,
                     'recall':len(positions)/len(gold) if gold else None,
                     'rr':1/min(positions) if positions else 0. if gold else None,
                     'no_evidence':int(not found),'retrieval_ms':result['retrieval_ms']})
    supported=[r for r in rows if r['gold']]
    unsupported=[r for r in rows if not r['gold']]
    summary={'method':method,'k':k,'supported_n':len(supported),'unsupported_n':len(unsupported),
             'hit_at_k':mean(r['hit'] for r in supported),'evidence_recall_at_k':mean(r['recall'] for r in supported),
             'mrr_at_k':mean(r['rr'] for r in supported),'mean_retrieval_ms':mean(r['retrieval_ms'] for r in rows),
             'unsupported_no_candidate_rate':mean(r['no_evidence'] for r in unsupported) if unsupported else None}
    return summary,rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--method',choices=['sparse','dense','hybrid'],default='sparse')
    p.add_argument('--k',type=int,default=5)
    p.add_argument('--query-file')
    p.add_argument('--min-score',type=float)
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    summary,rows=evaluate(a.method,a.k,a.query_file,a.min_score)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    for r in rows:
        if r['recall'] is not None and r['recall']<1 or not r['gold']:
            print(r['id'],r['gold'] or 'unsupported','->',r['retrieved'] or '(none)')
    if a.output:
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


if __name__=='__main__':
    main()
