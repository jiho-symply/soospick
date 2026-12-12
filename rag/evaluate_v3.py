"""Reproduce the v3 retrieval and rendered Agent context experiments."""
from __future__ import annotations

import argparse
import csv
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import platform
from statistics import mean
from time import perf_counter

from .integration import build_modeling_context
from .retriever import (
    DEFAULT_MODEL,
    _default_index,
    _eligible,
    _result,
    format_context,
    get_core_rules,
)

TOP_K = (1, 3, 5, 10, 15)
METHODS = ("sparse", "dense", "hybrid")
HERE = Path(__file__).resolve().parent
UNSUPPORTED_EXECUTION = {"schema_unsupported", "solver_unverified"}


def evidence_metrics(ids, gold, denominator):
    if not gold:
        return dict(hit=None, recall=None, rr=None, precision=None, all_required=None)
    positions = [i for i, rid in enumerate(ids, 1) if rid in gold]
    return dict(
        hit=int(bool(positions)),
        recall=len(positions) / len(gold),
        rr=1 / positions[0] if positions else 0.0,
        precision=len(positions) / denominator if denominator else 0.0,
        all_required=int(len(positions) == len(gold)),
    )


def load_questions(path, index):
    questions = json.loads(path.read_text(encoding="utf-8"))
    if not questions or len({q["id"] for q in questions}) != len(questions):
        raise ValueError(f"Empty or duplicate question IDs in {path}")
    for question in questions:
        eligible = {
            row["id"] for row in index.rows if _eligible(row, question["mode"], None)
        }
        gold = question["gold"]
        if len(set(gold)) != len(gold) or not set(gold) <= eligible:
            raise ValueError(f"Duplicate or ineligible evidence label for {question['id']}")
    return questions


def score_case(question, evaluation, ids, context, *, denominator, query_count=0,
               candidate_ids=None, retrieval_ms=None, context_build_ms=None):
    gold = set(question["gold"])
    return {
        "id": question["id"],
        "type": question.get("type", "development" if gold else "ungrounded"),
        "mode": question["mode"],
        "stage": evaluation,
        "query_count": query_count,
        "gold": "|".join(question["gold"]),
        "ids": "|".join(ids),
        "candidate_ids": None if candidate_ids is None else "|".join(candidate_ids),
        **evidence_metrics(ids, gold, denominator),
        "no_candidates": None if candidate_ids is None else int(not candidate_ids),
        "retrieval_ms": retrieval_ms,
        "context_build_ms": context_build_ms,
        "chunk_count": len(ids),
        "context_chars": len(context),
    }


def evaluate_setting(index, method, model, k, questions):
    results = []
    for q in questions:
        mode = q["mode"]
        retrieval = index.retrieve(q["query"], k, mode=mode)
        ids = [hit["id"] for hit in retrieval["hits"]]
        results.append(score_case(
            q, "retrieval_only", ids, format_context(retrieval),
            denominator=k, query_count=1, candidate_ids=ids,
            retrieval_ms=retrieval["retrieval_ms"],
        ))
        for stage, inputs in (
            ("context_single", [q["query"]]),
            ("context_multi", q.get("subqueries", [q["query"]])),
        ):
            start = perf_counter()
            built = build_modeling_context(inputs, mode=mode, method=method, top_k=k, model_name=model)
            elapsed_ms = (perf_counter() - start) * 1000
            results.append(score_case(
                q, stage, built["context_ids"], built["context"],
                denominator=len(built["context_ids"]), query_count=len(built["traces"]),
                candidate_ids=built["retrieved_ids"],
                retrieval_ms=sum(trace["retrieval_ms"] for trace in built["traces"]),
                context_build_ms=elapsed_ms,
            ))
    return results


def average(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return mean(values) if values else None


def summarize(rows):
    grounded = [r for r in rows if r["gold"]]
    ungrounded = [r for r in rows if not r["gold"]]
    execution_unsupported = [r for r in rows if r["type"] in UNSUPPORTED_EXECUTION]
    return {
        "questions": len(rows),
        "grounded": len(grounded),
        "ungrounded": len(ungrounded),
        "unverified_or_unsupported_execution": len(execution_unsupported),
        "hit": average(grounded, "hit"),
        "evidence_recall": average(grounded, "recall"),
        "mrr": average(grounded, "rr"),
        "precision": average(grounded, "precision"),
        "all_required": average(grounded, "all_required"),
        "mean_retrieval_ms": average(rows, "retrieval_ms"),
        "mean_context_build_ms": average(rows, "context_build_ms"),
        "mean_chunk_count": average(rows, "chunk_count"),
        "mean_context_chars": average(rows, "context_chars"),
        "ungrounded_no_candidate_rate": average(ungrounded, "no_candidates"),
        "unsupported_execution_no_candidate_rate": average(execution_unsupported, "no_candidates"),
    }


def full_context_rows(index, questions):
    full_contexts = {}
    for mode in {q["mode"] for q in questions}:
        rows = [_result(row, None, None) for row in index.rows if _eligible(row, mode, None)]
        ids = list(dict.fromkeys([row["id"] for row in get_core_rules(mode)] +
                                 [row["id"] for row in rows]))
        full_contexts[mode] = ids, format_context(rows, include_core=True, mode=mode)
    for question in questions:
        ids, context = full_contexts[question["mode"]]
        yield score_case(question, "full_context", ids, context, denominator=len(ids))


def package_versions():
    packages = {}
    for name in ("torch", "sentence-transformers", "transformers", "huggingface_hub"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return packages


def run(question_sets, methods, model, corpus):
    summary = []
    detail = []
    metadata = {
        "corpus_label": corpus, "python": platform.python_version(),
        "platform": platform.platform(), "dense_model": model,
        "packages": package_versions(), "top_k": TOP_K, "index_build_ms": {},
        "questions": {key: hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
                      for key, path in question_sets.items()},
    }
    _default_index.cache_clear()
    for method in methods:
        start = perf_counter()
        index = _default_index(method, model)
        metadata["index_build_ms"][method] = (perf_counter() - start) * 1000
        metadata["chunks"] = len(index.rows)
        metadata["corpus_sha256"] = hashlib.sha256(
            json.dumps(index.rows, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        metadata["core_ids"] = {
            mode: [row["id"] for row in get_core_rules(mode)]
            for mode in ("both", "rostering", "rerostering")
        }
        index.retrieve("간호사 근무조 staffing", top_k=1)
        for dataset, path in question_sets.items():
            questions = load_questions(path, index)
            if method == methods[0]:
                rows = list(full_context_rows(index, questions))
                heading = {"corpus": corpus, "dataset": dataset, "method": "full", "k": None}
                summary.append({**heading, "stage": "full_context", **summarize(rows)})
                detail.extend({**heading, **row} for row in rows)
            for k in TOP_K:
                heading = {"corpus": corpus, "dataset": dataset, "method": method, "k": k}
                rows = evaluate_setting(index, method, model, k, questions)
                for stage in ("retrieval_only", "context_single", "context_multi"):
                    summary.append({**heading, "stage": stage,
                                    **summarize([r for r in rows if r["stage"] == stage])})
                detail.extend({**heading, **row} for row in rows)
        print(f"{corpus}: {method} complete", flush=True)
    return metadata, summary, detail


def write_csv(path, data):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--methods", choices=METHODS, nargs="+", default=METHODS)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--corpus-label", default="v3")
    parser.add_argument("--dev-only", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("outputs/rag_v3"))
    args = parser.parse_args()
    sets = {"dev": HERE / "test_queries.json"}
    if not args.dev_only:
        sets["v3_review"] = HERE / "evaluation_queries_v3.json"
    args.output.mkdir(parents=True, exist_ok=True)
    metadata, summary, detail = run(sets, tuple(dict.fromkeys(args.methods)), args.model, args.corpus_label)
    (args.output / "run.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(args.output / "summary.csv", summary)
    write_csv(args.output / "queries.csv", detail)


if __name__ == "__main__":
    main()
