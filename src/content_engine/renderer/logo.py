"""CurionCore Old-Money Research Crest logo & mini masthead emblem generator."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Literal

from playwright.sync_api import sync_playwright


def _ticks_svg(cx: int, cy: int, r1: int, r2: int, color: str, accent: str, count: int = 48) -> str:
    lines: list[str] = []
    for i in range(count):
        ang = (2 * math.pi * i) / count
        is_major = i % 4 == 0
        inner = r1 - 10 if is_major else r1
        w = 3.2 if is_major else 1.5
        c = accent if is_major else color
        x1 = cx + inner * math.cos(ang)
        y1 = cy + inner * math.sin(ang)
        x2 = cx + r2 * math.cos(ang)
        y2 = cy + r2 * math.sin(ang)
        lines.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{c}" stroke-width="{w}" opacity="0.72"/>'
        )
    return "".join(lines)


def build_logo_html(variant: Literal["warm_emerald", "warm_oxblood"] = "warm_emerald") -> str:
    """Return 1080x1080 HTML for the warm Old-Money CurionCore research seal."""
    if variant == "warm_oxblood":
        bg = "#F3E6D1"
        grid_rgba = "124, 45, 18, 0.05"
        primary = "#5E1B18"
        brand_ink = "#3E1512"
        accent = "#B87A2B"
        warm_mid = "#7C2D12"
        grad_mid = "#FAF0DF"
        grad_edge = "#EEDDC1"
    else:
        bg = "#F4E9D7"
        grid_rgba = "154, 52, 18, 0.05"
        primary = "#1B3B2E"
        brand_ink = "#1B3B2E"
        accent = "#9A3412"
        warm_mid = "#C2842C"
        grad_mid = "#FBF3E4"
        grad_edge = "#F2E2C9"

    ticks = _ticks_svg(540, 540, 392, 408, primary, accent, 48)
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1080px; height: 1080px;
  background: {bg};
  background-image:
    linear-gradient(to right, rgba({grid_rgba}) 1px, transparent 1px),
    linear-gradient(to bottom, rgba({grid_rgba}) 1px, transparent 1px);
  background-size: 48px 48px;
  position: relative;
  display: flex; align-items: center; justify-content: center;
  font-family: Georgia, "Times New Roman", serif;
  color: {primary};
}}
svg.seal-bg {{ position: absolute; inset: 0; width: 1080px; height: 1080px; }}
.center {{
  position: relative; z-index: 2;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; gap: 14px;
}}
.top-meta {{
  font-family: "Inter", "Segoe UI", Arial, sans-serif;
  font-size: 20px; font-weight: 800; letter-spacing: 6px;
  color: {accent}; text-transform: uppercase; padding-left: 6px;
}}
.mono {{
  font-size: 268px; font-weight: 700; letter-spacing: -18px; line-height: 0.88;
  color: {primary}; padding-right: 14px;
}}
.divider {{
  width: 340px; height: 3px;
  background: linear-gradient(90deg, {warm_mid}, {accent}, {warm_mid});
  margin: 4px 0;
  border-radius: 2px;
}}
.brand {{
  font-family: Georgia, "Times New Roman", serif;
  font-size: 48px; font-weight: 700; letter-spacing: 10px;
  color: {brand_ink}; text-transform: uppercase; padding-left: 10px;
}}
.bottom-meta {{
  font-family: Georgia, "Times New Roman", serif;
  font-size: 23px; font-style: italic; font-weight: 600; letter-spacing: 3px;
  color: {accent};
}}
</style></head>
<body>
  <svg class="seal-bg" viewBox="0 0 1080 1080" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <radialGradient id="warmPaper" cx="50%" cy="46%" r="55%">
        <stop offset="0%" stop-color="#FFFDF7"/>
        <stop offset="72%" stop-color="{grad_mid}"/>
        <stop offset="100%" stop-color="{grad_edge}"/>
      </radialGradient>
    </defs>
    <circle cx="540" cy="540" r="434" fill="url(#warmPaper)" stroke="{primary}" stroke-width="8"/>
    <circle cx="540" cy="540" r="416" fill="none" stroke="{warm_mid}" stroke-width="3"/>
    {ticks}
    <circle cx="540" cy="540" r="374" fill="none" stroke="{accent}" stroke-width="2" opacity="0.48"/>
    <line x1="540" y1="166" x2="540" y2="210" stroke="{accent}" stroke-width="3.5"/>
    <line x1="540" y1="870" x2="540" y2="914" stroke="{accent}" stroke-width="3.5"/>
    <line x1="166" y1="540" x2="210" y2="540" stroke="{accent}" stroke-width="3.5"/>
    <line x1="870" y1="540" x2="914" y2="540" stroke="{accent}" stroke-width="3.5"/>
  </svg>
  <div class="center">
    <div class="top-meta">Research &middot; Archive</div>
    <div class="mono">CC</div>
    <div class="divider"></div>
    <div class="brand">CurionCore</div>
    <div class="bottom-meta">Est. MMXXVI</div>
  </div>
</body></html>"""


def render_brand_logo(
    output_path: Path,
    *,
    variant: Literal["warm_emerald", "warm_oxblood"] = "warm_emerald",
) -> Path:
    """Render the 1080x1080 CurionCore seal PNG to output_path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    html = build_logo_html(variant=variant)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1080, "height": 1080})
            page.set_content(html, wait_until="load")
            page.screenshot(path=str(output_path))
        finally:
            browser.close()
    return output_path
