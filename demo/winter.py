"""Winter night background for the demo page: snowy village, falling snow, Santa and Rudolph.

Passed to Gradio's launch(); DEMO_WINTER=0 in the environment turns it off.
"""
from __future__ import annotations

import os
from pathlib import Path

_HERE = Path(__file__).parent


def style() -> dict:
    if os.getenv("DEMO_WINTER") == "0":
        return {}
    return {"css": (_HERE / "winter.css").read_text(encoding="utf-8"),
            "js": (_HERE / "winter.js").read_text(encoding="utf-8")}
