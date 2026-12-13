"""Use the local market artwork when available, with a self-contained winter fallback."""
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


# Only these optimized images are embedded. Never serve the design directory.
_MARKET = _HERE.resolve().parents[1] / "design-assets" / "xmas-market" / "demo" / "hd"
_ART = ("village", "char1", "char2", "char3", "sleigh-market", "rudolph-snow", "star-snow",
        "momonga", "kurimanju", "shisa", "rakko", "kanichan", "pochette", "anoko", "kabutomushi")


def market_enabled() -> bool:
    """Public checkouts without the artwork use the original winter theme."""
    return (os.getenv("DEMO_WINTER") != "0"
            and os.getenv("DEMO_THEME", "market") == "market"
            and all((_HERE / f"market.{ext}").is_file() for ext in ("css", "js"))
            and all((_MARKET / f"{name}.webp").is_file() for name in _ART))


def style() -> dict:
    if os.getenv("DEMO_WINTER") == "0":
        return {}
    css = (_HERE / "winter.css").read_text(encoding="utf-8")
    if market_enabled():
        market = (_HERE / "market.css").read_text(encoding="utf-8")
        script = (_HERE / "market.js").read_text(encoding="utf-8")
        for name in _ART:
            data = (_MARKET / f"{name}.webp").read_bytes()
            url = "data:image/webp;base64," + base64.b64encode(data).decode("ascii")
            market = market.replace(f"@{name}@", url)
        return {"css": css + "\n" + market, "js": script, "head": _FONTS}
    return {"css": css, "js": (_HERE / "winter.js").read_text(encoding="utf-8"), "head": _FONTS}
