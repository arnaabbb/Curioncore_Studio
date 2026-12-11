"""Playwright PNG slide exporter and optional Edge-TTS + FFmpeg Reel assembler."""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright

from content_engine.models import CarouselSlide, ContentProject, ReelScene
from content_engine.renderer.themes import THEMES, render_inline_svg_chart

TEMPLATES_DIR = Path(__file__).parent / "templates"


def _jinja_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "j2"]),
    )


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return slug[:48] or "instagram-post"


def render_slide_html(
    slide: CarouselSlide,
    *,
    total_slides: int,
    theme_name: str,
    brand_name: str,
    brand_handle: str,
    fallback_citation: str,
) -> str:
    """Render a single carousel slide to self-contained HTML."""
    palette = THEMES.get(theme_name, THEMES["journal_cream"])
    chart_svg = render_inline_svg_chart(slide.chart, palette)
    template = _jinja_env().get_template("carousel_slide.html.j2")
    return template.render(
        slide=slide,
        total_slides=total_slides,
        theme=palette,
        brand_name=brand_name,
        brand_handle=brand_handle,
        fallback_citation=fallback_citation,
        chart_svg=chart_svg,
    )


def render_reel_scene_html(
    scene: ReelScene,
    *,
    total_scenes: int,
    theme_name: str,
    brand_name: str,
    brand_handle: str,
    source_note: str,
) -> str:
    """Render a 1080x1920 vertical Reel scene card to self-contained HTML."""
    palette = THEMES.get(theme_name, THEMES["journal_cream"])
    chart_svg = render_inline_svg_chart(scene.chart, palette)
    template = _jinja_env().get_template("reel_scene.html.j2")
    return template.render(
        scene=scene,
        total_scenes=total_scenes,
        theme=palette,
        brand_name=brand_name,
        brand_handle=brand_handle,
        source_note=source_note,
        chart_svg=chart_svg,
    )


@dataclass
class ExportResult:
    """Paths and status returned after exporting a ContentProject."""

    export_dir: Path
    slide_paths: list[Path]
    caption_path: Path
    source_path: Path
    preview_path: Path
    reel_path: Path | None = None
    reel_note: str = ""
    reel_scene_paths: list[Path] = field(default_factory=list)


def _write_preview_html(
    export_dir: Path,
    project: ContentProject,
    slide_paths: list[Path],
    reel_path: Path | None,
) -> Path:
    slides_html = "".join(
        f'<div class="card"><img src="slides/{p.name}" alt="Slide {idx}"/>'
        f'<div class="label">Slide {idx:02d}</div></div>'
        for idx, p in enumerate(slide_paths, start=1)
    )
    video_html = (
        f'<section class="reel"><h2>Narrated Reel (MP4)</h2>'
        f'<video controls width="360" src="{reel_path.name}"></video></section>'
        if reel_path and reel_path.exists()
        else ""
    )
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{escape(project.deck.title)} — Export Preview</title>
  <style>
    body {{ font-family: Inter, Arial, sans-serif; background: #F6F3EC; color: #141413; margin: 0; padding: 32px; }}
    h1 {{ font-family: Georgia, serif; margin-bottom: 6px; }}
    .meta {{ color: #57534E; margin-bottom: 24px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 20px; }}
    .card {{ background: #FFFDF8; border: 1px solid #D6CFC2; border-radius: 12px; padding: 12px; }}
    .card img {{ width: 100%; border-radius: 8px; display: block; }}
    .label {{ margin-top: 8px; font-weight: 600; font-size: 13px; color: #9A3412; }}
    pre {{ background: #EFECE2; padding: 16px; border-radius: 10px; white-space: pre-wrap; border: 1px solid #D6CFC2; }}
    .reel {{ margin-top: 32px; }}
  </style>
</head>
<body>
  <h1>{escape(project.deck.title)}</h1>
  <div class="meta">Source: {escape(project.source.citation_label)} &bull; Theme: {escape(project.theme)}</div>
  <div class="grid">{slides_html}</div>
  {video_html}
  <h2>Instagram Caption</h2>
  <pre>{escape(project.deck.caption)}\n\n{escape(" ".join(project.deck.hashtags))}</pre>
</body>
</html>"""
    preview_path = export_dir / "preview.html"
    preview_path.write_text(html, encoding="utf-8")
    return preview_path


async def _synthesize_scene_audio(text: str, voice_name: str, audio_path: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice_name)
    await communicate.save(str(audio_path))


def _assemble_reel_mp4(
    project: ContentProject,
    scene_paths: list[Path],
    export_dir: Path,
) -> tuple[Path | None, str]:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return None, "FFmpeg is not installed on PATH; exported 9:16 scene PNGs instead of MP4."

    audio_dir = export_dir / "reel_audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    clip_paths: list[Path] = []

    try:
        for scene, img_path in zip(project.reel.scenes, scene_paths):
            mp3_path = audio_dir / f"scene_{scene.scene_number:02d}.mp3"
            asyncio.run(_synthesize_scene_audio(scene.narration, project.reel.voice_name, mp3_path))
            clip_path = audio_dir / f"clip_{scene.scene_number:02d}.mp4"
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-loop",
                    "1",
                    "-i",
                    str(img_path),
                    "-i",
                    str(mp3_path),
                    "-c:v",
                    "libx264",
                    "-tune",
                    "stillimage",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-pix_fmt",
                    "yuv420p",
                    "-shortest",
                    str(clip_path),
                ],
                check=True,
                capture_output=True,
            )
            clip_paths.append(clip_path)

        concat_list = audio_dir / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in clip_paths),
            encoding="utf-8",
        )
        reel_mp4 = export_dir / "reel.mp4"
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(reel_mp4),
            ],
            check=True,
            capture_output=True,
        )
        return reel_mp4, "Exported narrated reel.mp4 via Edge-TTS + FFmpeg."
    except Exception as exc:
        return None, f"Reel MP4 assembly skipped: {exc}"


def export_project(
    project: ContentProject,
    exports_root: Path,
    *,
    brand_name: str = "CurionCore",
    include_reel: bool = False,
) -> ExportResult:
    """Render Carousel PNGs (and optional Reel scenes/MP4) to exports_root/<slug>/."""
    slug = f"{project.project_id}_{_slugify(project.deck.title)}"
    export_dir = exports_root / slug
    slides_dir = export_dir / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)

    slide_paths: list[Path] = []
    reel_scene_paths: list[Path] = []
    total_slides = len(project.deck.slides)
    total_scenes = len(project.reel.scenes)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1080, "height": 1350})
            for slide in project.deck.slides:
                html = render_slide_html(
                    slide,
                    total_slides=total_slides,
                    theme_name=project.theme,
                    brand_name=brand_name,
                    brand_handle=project.brand_handle,
                    fallback_citation=project.source.citation_label,
                )
                page.set_content(html, wait_until="load")
                out_file = slides_dir / f"slide_{slide.slide_number:02d}.png"
                page.screenshot(path=str(out_file))
                slide_paths.append(out_file)

            if include_reel and project.reel.scenes:
                reel_dir = export_dir / "reel_scenes"
                reel_dir.mkdir(parents=True, exist_ok=True)
                reel_page = browser.new_page(viewport={"width": 1080, "height": 1920})
                for scene in project.reel.scenes:
                    html = render_reel_scene_html(
                        scene,
                        total_scenes=total_scenes,
                        theme_name=project.theme,
                        brand_name=brand_name,
                        brand_handle=project.brand_handle,
                        source_note=project.reel.source_note or project.source.citation_label,
                    )
                    reel_page.set_content(html, wait_until="load")
                    scene_file = reel_dir / f"scene_{scene.scene_number:02d}.png"
                    reel_page.screenshot(path=str(scene_file))
                    reel_scene_paths.append(scene_file)
        finally:
            browser.close()

    caption_path = export_dir / "caption.txt"
    caption_body = f"{project.deck.caption}\n\n{' '.join(project.deck.hashtags)}\n"
    caption_path.write_text(caption_body, encoding="utf-8")

    source_path = export_dir / "source.json"
    source_path.write_text(
        json.dumps(project.source.model_dump(mode="json"), indent=2),
        encoding="utf-8",
    )

    reel_path: Path | None = None
    reel_note = ""
    if include_reel and reel_scene_paths:
        reel_path, reel_note = _assemble_reel_mp4(project, reel_scene_paths, export_dir)

    preview_path = _write_preview_html(export_dir, project, slide_paths, reel_path)
    return ExportResult(
        export_dir=export_dir,
        slide_paths=slide_paths,
        caption_path=caption_path,
        source_path=source_path,
        preview_path=preview_path,
        reel_path=reel_path,
        reel_note=reel_note,
        reel_scene_paths=reel_scene_paths,
    )
