"""Winter night background for the demo page: snowy village, falling snow, Santa and Rudolph.

Passed to Gradio's launch(); DEMO_WINTER=0 in the environment turns it off.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path

_HERE = Path(__file__).parent
# Heavy Korean weights for the title and bold text (Gradio's own page font is loaded the same way).
# Offline, the CSS falls back to the system Korean font.
_FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
          '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
          '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@700;800;900&display=swap">')


def style() -> dict:
    if os.getenv("DEMO_WINTER") == "0":
        return {}
    css = (_HERE / "winter.css").read_text(encoding="utf-8")
    if os.getenv("DEMO_THEME") == "market" and (_HERE / "market.css").exists():   # optional local theme
        return {"css": css + _market_css(), "js": (_HERE / "market.js").read_text(encoding="utf-8"), "head": _FONTS}
    return {"css": css, "js": (_HERE / "winter.js").read_text(encoding="utf-8"), "head": _FONTS}


def _image(name: str) -> str:
    """An image from demo/assets/ as a data URL, so the page needs no extra file route."""
    data = (_HERE / "assets" / name).read_bytes()
    return "data:image/webp;base64," + base64.b64encode(data).decode("ascii")


def _market_css() -> str:
    """Bright Christmas market theme: background image, cream cards, shooting star (DEMO_THEME=market)."""
    css = (_HERE / "market.css").read_text(encoding="utf-8")
    return css.replace("MARKET_BG", _image("market-bg.webp")).replace("MARKET_STAR", _image("market-star.webp"))
