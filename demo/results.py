"""Saved benchmark results (bench/results/*.csv) for comparing a demo run with the Oracle.

Any CSV there with the benchmark's columns is read; the newest file that has the case wins.
Stage 1 does not depend on the scenario or seed (same month-start requests), so for stage 1
any saved Oracle row of the same ward is used when the exact case is missing.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "bench" / "results"
NEEDED = {"runner", "instance", "scenario", "seed", "stage", "status", "soft_total"}


def _frames():
    for path in sorted(RESULTS.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            df = pd.read_csv(path, encoding="utf-8-sig")
        except Exception:  # noqa: BLE001 - skip unreadable files
            continue
        if NEEDED <= set(df.columns):
            yield path, df


def _row(series, path: Path) -> dict:
    out = {k: (None if pd.isna(v) else v) for k, v in series.to_dict().items()}
    out["source"] = f"bench/results/{path.name} ({datetime.fromtimestamp(path.stat().st_mtime):%m/%d %H:%M})"
    return out


def stored(runner: str, instance: str, scenario: str, seed: int, stage: str) -> dict | None:
    fallback = None
    for path, df in _frames():
        hit = df[(df["runner"] == runner) & (df["instance"] == instance) & (df["stage"] == stage)]
        exact = hit[(hit["scenario"] == scenario) & (hit["seed"] == int(seed))]
        if len(exact):
            return _row(exact.iloc[0], path)
        if stage == "1_initial" and len(hit) and fallback is None:
            fallback = _row(hit.iloc[0], path)
    return fallback
