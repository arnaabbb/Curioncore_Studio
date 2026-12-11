"""Themes, inline SVG charts, Playwright PNG + ZIP exporter, and CurionCore icons."""

from __future__ import annotations

import io
import json
import math
import re
import zipfile
from dataclasses import dataclass
from html import escape
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright

from app.models import CarouselSlide, MobileProject, SlideChart

TEMPLATES_DIR = Path(__file__).parent / "templates"


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg_primary: str
    bg_card: str
    bg_tint: str
    text_primary: str
    text_muted: str
    accent: str
    accent_soft: str
    border: str
    rule: str


THEMES: dict[str, ThemePalette] = {
    "journal_cream": ThemePalette(
        name="WSJ / Academic Journal Cream",
        bg_primary="#F6F3EC",
        bg_card="#EFECE2",
        bg_tint="#E7E1D3",
        text_primary="#141413",
        text_muted="#57534E",
        accent="#9A3412",
        accent_soft="#B45309",
        border="#D6CFC2",
        rule="#1C1917",
    ),
    "dark_noir": ThemePalette(
        name="Dark Financial Noir",
        bg_primary="#0B0E11",
        bg_card="#141920",
        bg_tint="#1D242E",
        text_primary="#F8FAFC",
        text_muted="#94A3B8",
        accent="#10B981",
        accent_soft="#34D399",
        border="#273240",
        rule="#334155",
    ),
    "swiss_contrast": ThemePalette(
        name="Modern Swiss High-Contrast",
        bg_primary="#FFFFFF",
        bg_card="#F4F4F5",
        bg_tint="#E4E4E7",
        text_primary="#09090B",
        text_muted="#52525B",
        accent="#1D4ED8",
        accent_soft="#2563EB",
        border="#D4D4D8",
        rule="#09090B",
    ),
}


def render_inline_svg_chart(chart: SlideChart | None, palette: ThemePalette) -> str:
    if chart is None:
        return ""
    width = 880
    bar_row_height = 68
    top_pad = 54 if chart.title else 18
    height = top_pad + len(chart.labels) * bar_row_height + 20
    max_val = max(max(abs(v) for v in chart.values), 1e-6)
    has_negative = any(v < 0 for v in chart.values)
    max_pos = max([v for v in chart.values if v > 0], default=0.0)
    max_neg = max([abs(v) for v in chart.values if v < 0], default=0.0)
    span = max((max_pos + max_neg) if has_negative else max_val, 1e-6)
    bar_x = 260
    max_bar_w = 470
    zero_x = bar_x + round((max_neg / span) * max_bar_w, 1) if has_negative else bar_x

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'xmlns="http://www.w3.org/2000/svg">'
    ]
    if chart.title:
        parts.append(
            f'<text x="0" y="28" fill="{palette.text_muted}" font-family="Inter, Arial, sans-serif" '
            f'font-size="22" font-weight="700" letter-spacing="1.4">{escape(chart.title.upper())}</text>'
        )
    for idx, (label, value) in enumerate(zip(chart.labels, chart.values)):
        y = top_pad + idx * bar_row_height
        val_text = f"{chart.unit_prefix}{value:g}{chart.unit_suffix}"
        parts.append(
            f'<text x="0" y="{y + 30}" fill="{palette.text_primary}" '
            f'font-family="Inter, Arial, sans-serif" font-size="24" font-weight="600">'
            f"{escape(label[:22])}</text>"
        )
        parts.append(
            f'<rect x="{bar_x}" y="{y + 8}" width="{max_bar_w}" height="32" rx="6" fill="{palette.bg_tint}" />'
        )
        if value < 0:
            neg_w = max(8.0, round((abs(value) / span) * max_bar_w, 1))
            parts.append(
                f'<rect x="{round(zero_x - neg_w, 1)}" y="{y + 8}" width="{neg_w}" height="32" rx="6" fill="{palette.text_muted}" />'
            )
        else:
            pos_w = max(8.0, round((value / span) * max_bar_w, 1)) if value > 0 else 4.0
            bar_fill = palette.accent if idx == len(chart.values) - 1 else palette.accent_soft
            parts.append(
                f'<rect x="{zero_x}" y="{y + 8}" width="{pos_w}" height="32" rx="6" fill="{bar_fill}" />'
            )
        if has_negative:
            parts.append(
                f'<line x1="{zero_x}" y1="{y + 4}" x2="{zero_x}" y2="{y + 44}" stroke="{palette.rule}" stroke-width="2" />'
            )
        parts.append(
            f'<text x="{bar_x + max_bar_w + 18}" y="{y + 32}" fill="{palette.text_primary}" '
            f'font-family="Inter, Arial, sans-serif" font-size="24" font-weight="800">'
            f"{escape(val_text)}</text>"
        )
    parts.append("</svg>")
    return "".join(parts)


def render_slide_html(
    slide: CarouselSlide,
    *,
    total_slides: int,
    theme_name: str,
    brand_name: str,
    brand_handle: str,
    fallback_citation: str,
) -> str:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "j2"]),
    )
    palette = THEMES.get(theme_name, THEMES["journal_cream"])
    template = env.get_template("carousel_slide.html.j2")
    return template.render(
        slide=slide,
        total_slides=total_slides,
        theme=palette,
        brand_name=brand_name,
        brand_handle=brand_handle,
        fallback_citation=fallback_citation,
        chart_svg=render_inline_svg_chart(slide.chart, palette),
    )


def _slugify(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")[:48] or "curioncore-post"


def export_project_pngs(project: MobileProject, exports_root: Path) -> tuple[Path, list[Path]]:
    """Render all slides to 1080x1350 PNGs and save caption + source metadata."""
    slug = f"{project.project_id}_{_slugify(project.deck.title)}"
    export_dir = exports_root / slug
    slides_dir = export_dir / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)

    slide_paths: list[Path] = []
    total = len(project.deck.slides)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1080, "height": 1350})
            for slide in project.deck.slides:
                html_str = render_slide_html(
                    slide,
                    total_slides=total,
                    theme_name=project.theme,
                    brand_name=project.brand_name,
                    brand_handle=project.brand_handle,
                    fallback_citation=project.source.citation_label,
                )
                page.set_content(html_str, wait_until="load")
                out = slides_dir / f"slide_{slide.slide_number:02d}.png"
                page.screenshot(path=str(out))
                slide_paths.append(out)
        finally:
            browser.close()

    (export_dir / "caption.txt").write_text(
        f"{project.deck.caption}\n\n{' '.join(project.deck.hashtags)}\n",
        encoding="utf-8",
    )
    (export_dir / "source.json").write_text(
        json.dumps(project.source.model_dump(mode="json"), indent=2),
        encoding="utf-8",
    )
    return export_dir, slide_paths


def build_export_zip_bytes(export_dir: Path) -> bytes:
    """Package slides/*.png, caption.txt, and source.json into an Android-ready ZIP."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for png in sorted((export_dir / "slides").glob("*.png")):
            zf.write(png, arcname=f"slides/{png.name}")
        for extra in ("caption.txt", "source.json"):
            p = export_dir / extra
            if p.exists():
                zf.write(p, arcname=extra)
    return buf.getvalue()


def generate_pwa_icons(static_dir: Path) -> None:
    """Generate 192x192 and 512x512 CurionCore #5 seal PNG icons for Android PWA."""
    static_dir.mkdir(parents=True, exist_ok=True)
    icon_512 = static_dir / "icon-512.png"
    icon_192 = static_dir / "icon-192.png"
    if icon_512.exists() and icon_192.exists():
        return

    ticks = []
    for i in range(48):
        ang = (2 * math.pi * i) / 48
        is_major = i % 4 == 0
        inner = 382 if is_major else 392
        w = 3.2 if is_major else 1.5
        c = "#9A3412" if is_major else "#1B3B2E"
        ticks.append(
            f'<line x1="{540 + inner * math.cos(ang):.1f}" y1="{540 + inner * math.sin(ang):.1f}" '
            f'x2="{540 + 408 * math.cos(ang):.1f}" y2="{540 + 408 * math.sin(ang):.1f}" '
            f'stroke="{c}" stroke-width="{w}" opacity="0.72"/>'
        )
    html_icon = f"""<!DOCTYPE html>
<html><body style="margin:0;width:512px;height:512px;background:#F4E9D7;display:flex;align-items:center;justify-content:center;">
<svg width="512" height="512" viewBox="0 0 1080 1080" xmlns="http://www.w3.org/2000/svg">
  <circle cx="540" cy="540" r="434" fill="#FBF3E4" stroke="#1B3B2E" stroke-width="10"/>
  <circle cx="540" cy="540" r="416" fill="none" stroke="#C2842C" stroke-width="4"/>
  {"".join(ticks)}
  <text x="540" y="610" text-anchor="middle" font-family="Georgia, serif" font-size="310" font-weight="700" letter-spacing="-18" fill="#1B3B2E">CC</text>
  <text x="540" y="750" text-anchor="middle" font-family="Georgia, serif" font-size="52" font-weight="700" letter-spacing="8" fill="#9A3412">CURIONCORE</text>
</svg></body></html>"""

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 512, "height": 512})
            page.set_content(html_icon, wait_until="load")
            page.screenshot(path=str(icon_512))
            page.set_viewport_size({"width": 192, "height": 192})
            page.evaluate("document.querySelector('svg').setAttribute('width','192');document.querySelector('svg').setAttribute('height','192');document.body.style.width='192px';document.body.style.height='192px';")
            page.screenshot(path=str(icon_192))
        finally:
            browser.close()
