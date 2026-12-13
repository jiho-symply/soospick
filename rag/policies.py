"""Retrieve revision-scoped fictional policy evidence for bench and Agent handoff."""
from __future__ import annotations

from datetime import date
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from .retriever import SparseIndex

CATALOG = Path(__file__).with_name("synthetic_policies.json")
NIGHT_HEAD_NURSE_MINIMUM = "night_head_nurse_minimum"
POLICY_KEYS = frozenset({"change_cap", "fairness", "preferences", NIGHT_HEAD_NURSE_MINIMUM})
STAFFING_CLAUSE = "야간 근무조에 책임간호사(HeadNurse)를 최소 {minimum}명 배치한다."


def iso_date(value: str) -> str:
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("Expected a canonical ISO date")
    return value


def _read_catalog(source: bytes):
    rows = json.loads(source)
    required = {
        "id", "title", "text", "aliases", "hospital_id", "rule_key", "revision",
        "approval", "published_on", "effective_from", "effective_until", "section",
    }
    revisions = set()
    ids = set()
    for row in rows:
        is_staffing = row.get("rule_key") == NIGHT_HEAD_NURSE_MINIMUM
        expected = required | {"minimum", "overrides"} if is_staffing else required
        if (row.keys() != expected or row["id"] in ids or row["rule_key"] not in POLICY_KEYS
                or row["approval"] not in {"approved", "draft"}
                or type(row["revision"]) is not int or row["revision"] < 1
                or any(not isinstance(row[k], str) or not row[k].strip()
                       for k in ("id", "title", "text", "aliases", "hospital_id", "section"))):
            raise ValueError(f"Invalid policy record: {row.get('id')}")
        identity = row["hospital_id"], row["rule_key"], row["revision"]
        if identity in revisions:
            raise ValueError(f"Duplicate policy revision: {identity}")
        revisions.add(identity)
        ids.add(row["id"])
        iso_date(row["published_on"])
        first, last = iso_date(row["effective_from"]), row["effective_until"]
        if last is not None and iso_date(last) <= first:
            raise ValueError(f"Invalid effective interval: {row['id']}")
        if is_staffing and (type(row["minimum"]) is not int or row["minimum"] < 1
                            or row["text"] != STAFFING_CLAUSE.format(minimum=row["minimum"])):
            raise ValueError(f"Invalid staffing minimum or inconsistent clause: {row['id']}")
    by_id = {row["id"]: row for row in rows}
    for row in rows:
        target_id = row.get("overrides")
        if target_id is None:
            continue
        target = by_id.get(target_id) if isinstance(target_id, str) else None
        if (target is None or target.get("rule_key") != row["rule_key"]
                or target["hospital_id"] != row["hospital_id"]
                or target["approval"] != "approved" or target.get("overrides") is not None
                or row["revision"] <= target["revision"]
                or row["published_on"] < target["published_on"]
                or row["effective_from"] < target["effective_from"]
                or row["effective_until"] is None
                or (target["effective_until"] is not None
                    and row["effective_until"] > target["effective_until"])):
            raise ValueError(f"Invalid temporary override: {row['id']} -> {target_id}")
    return rows, hashlib.sha256(source).hexdigest()


class PolicyIndex:
    """Scope supplied by trusted metadata; dates have separate observation and effect roles."""

    def __init__(self, catalog: Path | bytes = CATALOG):
        source = catalog if isinstance(catalog, bytes) else catalog.read_bytes()
        self.rows, self.snapshot_sha256 = _read_catalog(source)
        self.index = SparseIndex([dict(row, formula="") for row in self.rows])

    def eligible(self, *, hospital_id, rule_key, observed_on, applies_on):
        applicable = [
            i for i, row in enumerate(self.rows)
            if row["hospital_id"] == hospital_id and row["rule_key"] == rule_key
            and row["approval"] == "approved" and row["published_on"] <= observed_on
            and row["effective_from"] <= applies_on
            and (row["effective_until"] is None or applies_on < row["effective_until"])
        ]
        overridden = {self.rows[i].get("overrides") for i in applicable}
        return [i for i in applicable if self.rows[i]["id"] not in overridden]

    def ranked(self, query, indexes, top_k):
        scores = self.index.scores(query)
        return sorted((i for i in indexes if scores[i] > 0),
                      key=lambda i: (-scores[i], self.rows[i]["id"]))[:top_k]

    def evidence(self, indexes):
        hits = []
        for rank, i in enumerate(indexes, 1):
            row = self.rows[i]
            source = {
                "kind": "synthetic",
                "document_id": f"{row['hospital_id']}-ROSTER",
                "file": "rag/synthetic_policies.json",
                "record_id": row["id"],
                "clause_sha256": hashlib.sha256(row["text"].encode("utf-8")).hexdigest(),
            }
            hits.append(dict(row, rank=rank, source=source))
        return hits

    def retrieve(self, query: str, *, hospital_id: str, rule_key: str,
                 observed_on: str, applies_on: str, top_k: int = 3) -> dict:
        if not isinstance(query, str) or not query.strip() or type(top_k) is not int or top_k < 1:
            raise ValueError("A nonempty query and positive integer top_k are required")
        observed_on, applies_on = iso_date(observed_on), iso_date(applies_on)
        scope = dict(hospital_id=hospital_id, rule_key=rule_key, observed_on=observed_on,
                     applies_on=applies_on)
        eligible = self.eligible(**scope)
        if len(eligible) > 1:
            status, reason, hits = "needs_clarification", "overlapping_approved_revisions", []
        else:
            selected = self.ranked(query, eligible, top_k)
            hits = self.evidence(selected)
            status = "candidates" if hits else "no_evidence"
            reason = None if hits else ("query_has_no_match" if eligible else "no_eligible_revision")
        return {"status": status, "reason": reason, "hits": hits, "scope": scope,
                "snapshot_sha256": self.snapshot_sha256}


@lru_cache(maxsize=2)
def _index(snapshot: bytes):
    return PolicyIndex(snapshot)


def retrieve_policy(query: str, *, hospital_id: str, rule_key: str, observed_on: str,
                    applies_on: str, top_k: int = 3) -> dict:
    """Return admissible policy candidates. Never turn them into solver instructions."""
    return _index(CATALOG.read_bytes()).retrieve(query, hospital_id=hospital_id, rule_key=rule_key,
                             observed_on=observed_on, applies_on=applies_on, top_k=top_k)


def format_policy_context(result: dict) -> str:
    """Render only admitted passages with their revision and effective interval."""
    hits = result["hits"]
    if not hits:
        return f"시뮬레이션 내규 근거 없음 ({result['reason']}). 확인이 필요합니다."
    return "\n".join(
        f"[{p['id']}] {p['hospital_id']} {p['section']} rev {p['revision']}; "
        f"published {p['published_on']}; effective {p['effective_from']}.."
        f"{p['effective_until'] or 'open'}"
        + (f"; temporarily overrides {p['overrides']}" if p.get("overrides") else "")
        + f"\n{p['text']}\n"
        f"출처(가상): {p['source']['document_id']} | {p['source']['file']} | {p['source']['record_id']}"
        for p in hits
    )
