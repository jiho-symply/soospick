"""Convenience interface for the agent; retrieval only, not a decision gate."""
from __future__ import annotations

from collections.abc import Sequence
from .retriever import retrieve_knowledge, get_core_rules, format_context, DEFAULT_MODEL


def build_modeling_context(
    queries: str | Sequence[str], *, mode: str, method: str = 'sparse',
    top_k: int = 10, model_name: str = DEFAULT_MODEL,
) -> dict:
    """Retrieve for each observed requirement, then combine core and unique hits.

    Defaults are provisional, based on the v2 development-set results.
    ``top_k`` is per query, not a global context budget. No LLM, solver, future
    event data, or evaluation labels are accessed here. The caller must assess
    relevance and sufficiency, validate inputs, and verify the roster.
    """
    if isinstance(queries, str):
        queries = [queries]
    if not isinstance(queries, Sequence) or not queries or any(
        not isinstance(q, str) or not q.strip() for q in queries
    ):
        raise ValueError('queries must be a nonempty string or sequence of nonempty strings')
    queries = list(dict.fromkeys(q.strip() for q in queries))
    if mode not in ('rostering', 'rerostering', 'both'):
        raise ValueError('Unknown mode')
    core = get_core_rules(mode)
    traces = [retrieve_knowledge(q, top_k=top_k, mode=mode, method=method,
                                 model_name=model_name) for q in queries]
    unique = {}
    for trace in traces:
        for hit in trace['hits']:
            unique.setdefault(hit['id'], hit)
    hits = list(unique.values())
    missing_queries = [t['query'] for t in traces if not t['hits']]
    core_ids = [r['id'] for r in core]
    return {
        'status': 'candidates' if hits else 'no_evidence',
        'evidence_sufficiency': 'not_assessed',
        'mode': mode,
        'method': method,
        'top_k_per_query': top_k,
        'core_ids': core_ids,
        'retrieved_ids': list(unique),
        'context_ids': list(dict.fromkeys(core_ids + list(unique))),
        'missing_queries': missing_queries,
        'traces': traces,
        'context': format_context(hits, include_core=True, mode=mode),
        'warning': ('Search candidates are not proof of applicability or completeness. '
                    'Check each requirement against the evidence and actual observation. '
                    'Ask or report blocked if required information is missing. '
                    'Do not interpret a nonempty context as authorization or feasibility.'),
    }
