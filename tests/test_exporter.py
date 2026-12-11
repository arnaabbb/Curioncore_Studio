"""Tests for Playwright carousel/reel rendering and WSJ cream exporter."""

from pathlib import Path

from PIL import Image

from content_engine.agents.reviewer import ReviewAgent, draft_and_review
from content_engine.agents.writer import WriterAgent
from content_engine.llm.client import MockProvider
from content_engine.models import ContentProject
from content_engine.renderer.exporter import export_project
from content_engine.renderer.logo import render_brand_logo
from content_engine.sources.openalex import CURATED_STUDIES


def test_export_project_renders_1080x1350_carousel_and_9x16_reel_scenes(tmp_path: Path) -> None:
    llm = MockProvider()
    source = CURATED_STUDIES[0]
    deck, reel, review = draft_and_review(WriterAgent(llm), ReviewAgent(llm), source)
    project = ContentProject(
        theme="journal_cream",
        brand_handle="@the.evidence.ledger",
        source=source,
        deck=deck,
        reel=reel,
        review=review,
    )

    result = export_project(project, tmp_path, include_reel=True)

    assert len(result.slide_paths) == len(deck.slides)
    assert result.caption_path.exists()
    assert result.source_path.exists()
    assert result.preview_path.exists()

    with Image.open(result.slide_paths[0]) as img:
        assert img.size == (1080, 1350)

    assert len(result.reel_scene_paths) == len(reel.scenes)
    with Image.open(result.reel_scene_paths[0]) as r_img:
        assert r_img.size == (1080, 1920)


def test_render_brand_logo_outputs_1080x1080_png(tmp_path: Path) -> None:
    logo_path = render_brand_logo(tmp_path / "curioncore_logo.png", variant="warm_emerald")
    assert logo_path.exists()
    with Image.open(logo_path) as img:
        assert img.size == (1080, 1080)
