"""Comparison baseline runners for INRC-II 2-stage benchmark."""

from bench.baselines.greedy import run_greedy
from bench.baselines.llm_only import run_llm_only

__all__ = ["run_greedy", "run_llm_only"]
