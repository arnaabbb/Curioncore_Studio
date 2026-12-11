"""Editorial HTML/CSS renderer, SVG chart builder, and PNG/MP4 exporter."""

from content_engine.renderer.exporter import ExportResult, export_project, render_slide_html
from content_engine.renderer.themes import THEMES, ThemePalette, render_inline_svg_chart

__all__ = [
    "ExportResult",
    "THEMES",
    "ThemePalette",
    "export_project",
    "render_inline_svg_chart",
    "render_slide_html",
]
