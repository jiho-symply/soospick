"""3-axis benchmark and evaluation suite for soospick (INRC-II 28-day 2-stage)."""

# Preload OR-Tools before pandas/numpy on Windows Anaconda to avoid DLL symbol conflicts.
try:
    import ortools  # noqa: F401
except ImportError:
    pass
