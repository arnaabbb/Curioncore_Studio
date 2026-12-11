"""Visual themes and self-contained inline SVG chart generator."""

from __future__ import annotations

from dataclasses import dataclass
from html import escape

from content_engine.models import SlideChart


@dataclass(frozen=True)
class ThemePalette:
    """Color and typography tokens for slide templates."""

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
    """Build a crisp, zero-dependency inline SVG chart for carousel or reel cards."""
    if chart is None:
        return ""

    width = 880
    bar_row_height = 68
    top_pad = 54 if chart.title else 18
    height = top_pad + len(chart.labels) * bar_row_height + 20
    max_val = max(max(abs(v) for v in chart.values), 1e-6)

    parts: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(chart.title or "Data chart")}">'
    ]

    if chart.title:
        parts.append(
            f'<text x="0" y="28" fill="{palette.text_muted}" font-family="Inter, Arial, sans-serif" '
            f'font-size="22" font-weight="700" letter-spacing="1.4">{escape(chart.title.upper())}</text>'
        )

    bar_x = 260
    max_bar_w = 470
    has_negative = any(v < 0 for v in chart.values)
    max_pos = max([v for v in chart.values if v > 0], default=0.0)
    max_neg = max([abs(v) for v in chart.values if v < 0], default=0.0)
    span = (max_pos + max_neg) if has_negative else max_val
    span = max(span, 1e-6)
    zero_x = bar_x + round((max_neg / span) * max_bar_w, 1) if has_negative else bar_x

    for idx, (label, value) in enumerate(zip(chart.labels, chart.values)):
        y = top_pad + idx * bar_row_height
        track_fill = palette.bg_tint

        val_text = f"{chart.unit_prefix}{value:g}{chart.unit_suffix}"
        parts.append(
            f'<text x="0" y="{y + 30}" fill="{palette.text_primary}" '
            f'font-family="Inter, Arial, sans-serif" font-size="24" font-weight="600">'
            f"{escape(label[:22])}</text>"
        )
        parts.append(
            f'<rect x="{bar_x}" y="{y + 8}" width="{max_bar_w}" height="32" rx="6" fill="{track_fill}" />'
        )
        if value < 0:
            neg_w = max(8.0, round((abs(value) / span) * max_bar_w, 1))
            parts.append(
                f'<rect x="{round(zero_x - neg_w, 1)}" y="{y + 8}" width="{neg_w}" height="32" rx="6" fill="{palette.text_muted}" />'
            )
        else:
            pos_w = max(8.0, round((value / span) * max_bar_w, 1)) if value > 0 else 4.0
            is_highlight = idx == len(chart.values) - 1
            bar_fill = palette.accent if is_highlight else palette.accent_soft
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
