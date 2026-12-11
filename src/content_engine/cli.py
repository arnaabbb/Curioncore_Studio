"""Typer CLI for launching the Design Studio, rendering samples, and generating drafts."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import typer
import uvicorn
from rich.console import Console

from content_engine.agents.reviewer import ReviewAgent, draft_and_review
from content_engine.agents.writer import WriterAgent
from content_engine.config import get_settings
from content_engine.llm.client import create_llm_provider
from content_engine.models import ContentProject, MonetizationGoal
from content_engine.renderer.exporter import export_project
from content_engine.renderer.logo import render_brand_logo
from content_engine.sources.experiences import list_experience_notes
from content_engine.sources.openalex import CURATED_STUDIES, search_openalex

app = typer.Typer(help="$0 AI Research & Design Studio for Instagram Carousels & Reels.")
console = Console()


@app.command()
def studio(
    host: str = typer.Option("127.0.0.1", help="Bind address for local Design Studio."),
    port: int = typer.Option(8000, help="Port for local Design Studio."),
) -> None:
    """Launch the local browser Design Studio UI."""
    console.print(f"[bold green]Starting AI Design Studio[/bold green] at http://{host}:{port}")
    uvicorn.run("content_engine.studio.app:create_app", factory=True, host=host, port=port)


@app.command("render-sample")
def render_sample(
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream",
    include_reel: bool = typer.Option(False, help="Also render 9:16 Reel scenes / MP4."),
) -> None:
    """Render an offline curated study into 1080x1350 PNG slides immediately."""
    settings = get_settings()
    llm = create_llm_provider(settings)
    source = CURATED_STUDIES[0]
    deck, reel, review = draft_and_review(WriterAgent(llm), ReviewAgent(llm), source)
    project = ContentProject(
        theme=theme,
        brand_handle=settings.brand_handle,
        source=source,
        deck=deck,
        reel=reel,
        review=review,
    )
    result = export_project(
        project,
        settings.exports_dir,
        brand_name=settings.brand_name,
        include_reel=include_reel,
    )
    console.print(f"[bold green]Rendered {len(result.slide_paths)} slides[/bold green] -> {result.export_dir}")
    console.print(f"Open preview: {result.preview_path}")


@app.command()
def generate(
    topic: str = typer.Option("mental accounting spending", help="OpenAlex research topic query."),
    experience_file: Path | None = typer.Option(None, help="Optional Markdown file from data/experiences/."),
    include_reel: bool = typer.Option(False, help="Also export Reel scene PNGs / MP4."),
) -> None:
    """Fetch a real paper (or experience file), draft with AI, and export PNG slides."""
    settings = get_settings()
    if experience_file is not None:
        notes = list_experience_notes(experience_file.parent)
        matched = [n for n in notes if experience_file.stem.replace("_", " ").lower() in n.title.lower()]
        source = matched[0] if matched else notes[0]
    else:
        try:
            results = search_openalex(topic, limit=3, email=settings.openalex_email)
            source = results[0] if results else CURATED_STUDIES[0]
        except Exception as exc:
            console.print(f"[yellow]OpenAlex fallback ({exc}); using curated study.[/yellow]")
            source = CURATED_STUDIES[0]

    llm = create_llm_provider(settings)
    deck, reel, review = draft_and_review(
        WriterAgent(llm),
        ReviewAgent(llm),
        source,
        monetization_goal=MonetizationGoal.DM_LEAD_MAGNET,
    )
    project = ContentProject(
        theme=settings.theme,
        brand_handle=settings.brand_handle,
        source=source,
        deck=deck,
        reel=reel,
        review=review,
    )
    result = export_project(
        project,
        settings.exports_dir,
        brand_name=settings.brand_name,
        include_reel=include_reel,
    )
    console.print(f"[bold green]Exported[/bold green] {result.export_dir}")
    console.print(f"Preview: {result.preview_path}")


@app.command("render-logo")
def render_logo(
    variant: Literal["warm_emerald", "warm_oxblood"] = typer.Option(
        "warm_emerald", help="Warm old-money logo color variant."
    ),
    output: Path = typer.Option(
        Path("assets/curioncore_logo.png"), help="Destination PNG path."
    ),
) -> None:
    """Render the 1080x1080 CurionCore Old-Money Research Seal logo PNG."""
    saved = render_brand_logo(output, variant=variant)
    console.print(f"[bold green]Saved CurionCore logo[/bold green] -> {saved}")


if __name__ == "__main__":
    app()
