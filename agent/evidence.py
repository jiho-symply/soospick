"""Knowledge retrieval for the prompts. Code retrieves first; the LLM only reads the result."""
from __future__ import annotations

import re

from rag import build_modeling_context, format_context, retrieve_knowledge

NO_KNOWLEDGE = "(지식 검색을 쓰지 않는 설정입니다.)"


def _pattern(text: str) -> str:
    """Request text with numbers and IDs removed, so similar requests share one query."""
    return re.sub(r"[A-Z]{2}_\d+|\d+", "#", text).strip()


def interpretation_context(raws: list[dict], top_k: int = 3, max_queries: int = 8) -> tuple[str, list[str]]:
    """Scheduling knowledge for reading requests (request_interpretation category)."""
    queries = list(dict.fromkeys(_pattern(r["text"]) for r in raws))[:max_queries]
    hits = {}
    for q in queries:
        for hit in retrieve_knowledge(q, top_k=top_k, category="request_interpretation")["hits"]:
            hits.setdefault(hit["id"], hit)
    rows = list(hits.values())
    return (format_context(rows) if rows else NO_KNOWLEDGE), [r["id"] for r in rows]


def modeling_context(problem: str, texts: list[str], top_k: int = 4, max_queries: int = 6) -> tuple[str, list[str]]:
    """Scheduling + modeling knowledge for composing the model (core rules for the mode included)."""
    queries = list(dict.fromkeys(_pattern(t) for t in texts if t.strip()))[:max_queries]
    if not queries:
        queries = ["근무표 편성 기본 조건" if problem == "rostering" else "사건 반영 재편성"]
    ctx = build_modeling_context(queries, mode=problem, top_k=top_k)
    return ctx["context"], ctx["context_ids"]
