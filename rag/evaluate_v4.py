"""Evaluate evidence retrieval for natural requests and synthetic policy revisions."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

from agent.evidence import interpretation_context

from .policies import NIGHT_HEAD_NURSE_MINIMUM, PolicyIndex

CASES = Path(__file__).with_name("evaluation_queries_v4.json")
POLICY_SCOPE = ("hospital_id", "rule_key", "observed_on", "applies_on")


def read_cases(path=CASES):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def policy_result(index, case, k, condition):
    scope = {key: case[key] for key in POLICY_SCOPE}
    if condition == "scoped":
        return index.retrieve(case["query"], top_k=k, **scope)
    if condition == "unfiltered":
        pool = range(len(index.rows))
    elif condition == "hospital_rule_only":
        pool = [i for i, row in enumerate(index.rows)
                if row["hospital_id"] == scope["hospital_id"] and row["rule_key"] == scope["rule_key"]]
    else:
        raise ValueError(f"Unknown retrieval condition: {condition}")
    indices = index.ranked(case["query"], pool, k)
    return {"hits": index.evidence(indices), "reason": "baseline",
            "scope": scope, "snapshot_sha256": index.snapshot_sha256}


def retrieval_rows(cases, index):
    for case in cases:
        gold = set(case["evidence"])
        if case["track"] == "request":
            for k in (3, 5, 8):
                prompt, found = interpretation_context(case["requests"], top_k=k)
                condition = "agent_interpret" if k == 3 else "interpret_top_k"
                chars = len(prompt)
                names = set(found)
                yield {"id": case["id"], "track": "request", "condition": condition, "k": k,
                       "evidence": "|".join(found), "recall": len(gold & names) / len(gold),
                       "all_evidence": int(gold <= names), "inadmissible": None,
                       "abstention_when_no_evidence": None, "context_chars": chars}
            continue
        scope = {key: case[key] for key in POLICY_SCOPE}
        eligible = {index.rows[i]["id"] for i in index.eligible(**scope)}
        conditions = ["unfiltered", "scoped"]
        if case["rule_key"] == NIGHT_HEAD_NURSE_MINIMUM:
            conditions.append("hospital_rule_only")
        for k in (1, 3, 5):
            for condition in conditions:
                result = policy_result(index, case, k, condition)
                found = [row["id"] for row in result["hits"]]
                names = set(found)
                yield {"id": case["id"], "track": "policy", "condition": condition, "k": k,
                       "evidence": "|".join(found), "hospital_id": case["hospital_id"],
                       "source_records": "|".join(r["source"]["record_id"] for r in result["hits"]),
                       "clause_hashes": "|".join(r["source"]["clause_sha256"] for r in result["hits"]),
                       "rule_key": case["rule_key"], "observed_on": case["observed_on"],
                       "applies_on": case["applies_on"],
                       "recall": len(gold & names) / len(gold) if gold else None,
                       "all_evidence": int(gold <= names) if gold else None,
                       "inadmissible": int(bool(names - eligible)),
                       "abstention_when_no_evidence": int(not names) if not gold else None}


def summarize(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["track"], row["condition"], row.get("k")), []).append(row)
    out = []
    for (track, condition, k), selected in groups.items():
        metrics = {}
        for key in selected[0].keys() - {"id", "track", "condition", "k", "evidence", "source_records", "clause_hashes", *POLICY_SCOPE}:
            values = [r[key] for r in selected if r.get(key) is not None]
            if values:
                metrics[key] = {"mean": mean(values), "n": len(values)}
        out.append({"track":track, "condition":condition, "k":k, "cases":len(selected),
                    "metrics": dict(sorted(metrics.items()))})
    return out


def write_csv(path, rows):
    if rows:
        fields = list(dict.fromkeys(key for row in rows for key in row))
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--output", type=Path, default=Path("outputs/rag_v4"))
    args = parser.parse_args()
    index = PolicyIndex()
    cases = read_cases(args.cases)
    args.output.mkdir(parents=True, exist_ok=True)
    retrieval = list(retrieval_rows(cases, index))
    write_csv(args.output / "retrieval.csv", retrieval)
    summary = {"policy_snapshot": index.snapshot_sha256,
               "question_snapshot": hashlib.sha256(args.cases.read_bytes()).hexdigest(),
               "retrieval": summarize([
                   row for row in retrieval if row.get("rule_key") != NIGHT_HEAD_NURSE_MINIMUM
               ]),
               "staffing_retrieval": summarize([
                   row for row in retrieval if row.get("rule_key") == NIGHT_HEAD_NURSE_MINIMUM
               ])}
    (args.output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
