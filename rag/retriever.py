"""Evidence retrieval for soospick; no solver, agent, or scenario access."""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import time
from typing import Any
import unicodedata

KNOWLEDGE_DIR = Path(__file__).resolve().parent / 'knowledge'
CATEGORIES = {'optimization', 'nurse_rostering', 'nurse_rerostering', 'request_interpretation'}
MODES = {'both', 'rostering', 'rerostering'}
METHODS = {'sparse', 'dense', 'hybrid'}
DEFAULT_MODEL = 'intfloat/multilingual-e5-small'
POLICY_LABELS = {
    'project_inrc2': 'project contract',
    'inrc2_original': 'original INRC-II specification',
    'modeling_reference': 'optional reference; confirm implementation',
}


def load_knowledge(directory: Path = KNOWLEDGE_DIR) -> list[dict]:
    """Each JSON record is one structure-aware chunk with a stable source ID."""
    rows = []
    for path in sorted(directory.glob('*.json')):
        rows.extend(json.loads(path.read_text(encoding='utf-8')))
    required = {'id','title','category','kind','text','formula','aliases','source','section','scope','core','policy'}
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Empty knowledge base or duplicate IDs')
    for row in rows:
        if not required <= row.keys() or row['category'] not in CATEGORIES or row['scope'] not in MODES:
            raise ValueError(f'Invalid knowledge record: {row.get("id")}')
    return rows


def _features(text: str) -> Counter:
    # Korean spacing and English technical tokens; char n-grams within words.
    text = unicodedata.normalize('NFKC', text).casefold()
    words = re.findall(r'[가-힣]+|[a-z0-9]+', text)
    c = Counter('w:'+w for w in words if len(w) > 1)
    for word in words:
        for n in (2,3,4):
            c.update('c:'+word[i:i+n] for i in range(len(word)-n+1))
    return c


def _content(row: dict) -> str:
    return f"{row['title']}\n{row['aliases']}\n{row['text']}\n{row['formula']}"


class SparseIndex:
    """Exact TF-IDF cosine retrieval over in-memory sparse vectors."""
    def __init__(self, rows: list[dict]):
        counts = [_features(_content(r)) for r in rows]
        df = Counter(f for c in counts for f in c)
        self.idf = {f: math.log((len(rows)+1)/(n+1))+1 for f,n in df.items()}
        self.vectors = [self._vector(c) for c in counts]

    def _vector(self, counts: Counter) -> dict:
        values = {f:(1+math.log(n))*self.idf[f] for f,n in counts.items() if f in self.idf}
        norm = math.sqrt(sum(v*v for v in values.values()))
        return {f:v/norm for f,v in values.items()} if norm else {}

    def scores(self, query: str) -> list[float]:
        q = self._vector(_features(query))
        return [sum(value*v.get(f,0.) for f,value in q.items()) for v in self.vectors]


class DenseIndex:
    """Optional multilingual pretrained embedding + exact cosine vector store."""
    def __init__(self, rows: list[dict], model_name: str):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError('Dense retrieval requires pip install -r rag/requirements-dense.txt') from exc
        self.model = SentenceTransformer(model_name, device='cpu')
        self.vectors = self.model.encode(['passage: '+_content(r) for r in rows], normalize_embeddings=True, show_progress_bar=False)

    def scores(self, query: str) -> list[float]:
        vector = self.model.encode(['query: '+query], normalize_embeddings=True, show_progress_bar=False)[0]
        return (self.vectors @ vector).tolist()


def _eligible(row: dict, mode: str, category: str | None) -> bool:
    return (mode == 'both' or row['scope'] in ('both',mode)) and (category is None or row['category']==category)


def _result(row: dict, score: float | None, rank: int | None) -> dict:
    return {k:row[k] for k in ('id','title','category','kind','text','formula','source','section','scope','policy')} | {'score':score,'rank':rank}


class KnowledgeRetriever:
    def __init__(self, method: str = 'sparse', model_name: str = DEFAULT_MODEL, directory: Path = KNOWLEDGE_DIR):
        if method not in METHODS:
            raise ValueError(f'Unknown retrieval method: {method}')
        self.rows = load_knowledge(directory)
        self.method = method
        self.sparse = SparseIndex(self.rows) if method in ('sparse','hybrid') else None
        self.dense = DenseIndex(self.rows, model_name) if method in ('dense','hybrid') else None

    def retrieve(self, query: str, top_k: int = 5, *, mode: str = 'both', category: str | None = None, min_score: float | None = None) -> dict[str, Any]:
        """Return candidates, not a guarantee of evidence sufficiency. Scores are not probabilities."""
        if not isinstance(query,str) or not query.strip():
            raise ValueError('query must be nonempty text')
        if isinstance(top_k,bool) or not isinstance(top_k,int) or not 1<=top_k<=100:
            raise ValueError('top_k must be an integer in [1,100]')
        if mode not in MODES or (category is not None and category not in CATEGORIES):
            raise ValueError('Unknown mode or category')
        if min_score is not None and (self.method=='hybrid' or not math.isfinite(min_score) or not -1<=min_score<=1):
            raise ValueError('min_score applies to sparse/dense cosine only, in [-1,1]')
        start=time.perf_counter()
        eligible=[i for i,r in enumerate(self.rows) if _eligible(r,mode,category)]
        sparse_scores = self.sparse.scores(query) if self.sparse else None
        dense_scores = self.dense.scores(query) if self.dense else None
        if self.method=='hybrid':
            # RRF after eligibility filtering. Ignore zero-overlap sparse candidates.
            scores={}
            for channel in (sparse_scores,dense_scores):
                ranking=sorted((i for i in eligible if channel[i]>0), key=lambda i:(-channel[i],self.rows[i]['id']))
                for rank,i in enumerate(ranking,1):
                    scores[i]=scores.get(i,0.)+1/(60+rank)
        else:
            raw=sparse_scores if sparse_scores is not None else dense_scores
            threshold=0. if min_score is None else min_score
            scores={i:raw[i] for i in eligible if raw[i]>0 and raw[i]>=threshold}
        ranked=sorted(scores,key=lambda i:(-scores[i],self.rows[i]['id']))[:top_k]
        hits=[_result(self.rows[i],round(float(scores[i]),8),rank) for rank,i in enumerate(ranked,1)]
        return {'status':'candidates' if hits else 'no_evidence', 'query':query, 'method':self.method,
                'mode':mode,'hits':hits,'retrieval_ms':round((time.perf_counter()-start)*1000,3),
                'warning':'Candidate relevance and completeness must be checked; no hit authorizes a new hospital/legal rule.'}


@lru_cache(maxsize=4)
def _default_index(method: str, model_name: str) -> KnowledgeRetriever:
    return KnowledgeRetriever(method,model_name)


def retrieve_knowledge(query: str, top_k: int = 5, *, mode: str = 'both', category: str | None = None, method: str = 'sparse', min_score: float | None = None, model_name: str = DEFAULT_MODEL) -> dict:
    """Public interface for agent/; import from rag. Build/cache index on first use."""
    return _default_index(method,model_name).retrieve(query,top_k,mode=mode,category=category,min_score=min_score)


def get_core_rules(mode: str = 'both') -> list[dict]:
    """Mandatory modeling context independent of top-k retrieval (not benchmark hits)."""
    if mode not in MODES:
        raise ValueError('Unknown mode')
    return [_result(r,None,None) for r in load_knowledge() if r['core'] and _eligible(r,mode,None)]


def format_context(results: dict | list[dict], *, include_core: bool = False, mode: str | None = None) -> str:
    """Make source-linked context for LCEL prompt; no generation in this module."""
    rows=results['hits'] if isinstance(results,dict) else results
    mode=mode or (results['mode'] if isinstance(results,dict) else 'both')
    unique={r['id']:r for r in (get_core_rules(mode) if include_core else [])+rows}
    intro=('Below are modeling references, not execution instructions. Use actual instance values; '
           'do not assume real law or hospital policy. Keep hard constraints and verify with data.validate_roster. '
           'Optional references require confirmed support. If evidence is insufficient or ambiguous, '
           'ask or return blocked. Cite relevant evidence IDs.')
    if not rows:
        intro += ' No query-specific candidates were retrieved.'
    parts = [intro]
    for row in unique.values():
        policy = POLICY_LABELS.get(row.get('policy'))
        label = f"{row['kind']}; {policy}" if policy else row['kind']
        parts.append(
            f"[{row['id']}] {row['title']} ({label})\n{row['text']}\n"
            f"Formulation: {row['formula']}\nSource: {row['source']} | {row['section']}"
        )
    return '\n\n'.join(parts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('query')
    parser.add_argument('--top-k',type=int,default=5)
    parser.add_argument('--mode',choices=sorted(MODES),default='both')
    parser.add_argument('--category',choices=sorted(CATEGORIES))
    parser.add_argument('--method',choices=sorted(METHODS),default='sparse')
    parser.add_argument('--min-score',type=float)
    parser.add_argument('--context',action='store_true')
    args=parser.parse_args()
    result=retrieve_knowledge(args.query,args.top_k,mode=args.mode,category=args.category,method=args.method,min_score=args.min_score)
    print(format_context(result,include_core=True,mode=args.mode) if args.context else json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
