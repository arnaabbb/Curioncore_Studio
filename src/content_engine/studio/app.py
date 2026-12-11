"""FastAPI backend for the local AI Research & Design Studio."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from content_engine.agents.reviewer import ReviewAgent, draft_and_review
from content_engine.agents.writer import WriterAgent
from content_engine.config import Settings, get_settings
from content_engine.llm.client import BaseLLMProvider, create_llm_provider
from content_engine.models import (
    CarouselSlide,
    ContentPillar,
    ContentProject,
    MonetizationGoal,
    ReviewResult,
    SourceDocument,
)
from content_engine.renderer.exporter import export_project, render_slide_html
from content_engine.sources.arxiv_rss import (
    build_experience_source,
    fetch_arxiv_papers,
    fetch_rss_articles,
)
from content_engine.sources.experiences import list_experience_notes
from content_engine.sources.openalex import CURATED_STUDIES
from content_engine.sources.scholar import (
    resolve_domain_query,
    search_all_internet,
    search_scholar_openalex,
    search_semantic_scholar,
)

STUDIO_TEMPLATES_DIR = Path(__file__).parent / "templates"


class ExperienceInput(BaseModel):
    """User-entered real experience, article excerpt, or Google Scholar paper."""

    title: str
    story_text: str
    pillar: ContentPillar = ContentPillar.REAL_EXPERIENCES
    source_context: str = "Personal Real Experience"
    reference_url: str = ""
    authors: str = ""
    year: int | None = None


class GenerateRequest(BaseModel):
    """Request payload to draft a ContentProject with AI."""

    source: SourceDocument | None = None
    experience_input: ExperienceInput | None = None
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream"
    monetization_goal: MonetizationGoal = MonetizationGoal.DM_LEAD_MAGNET
    angle_style: str = "auto"


class PreviewSlideRequest(BaseModel):
    """Render payload for live slide preview."""

    slide: CarouselSlide
    total_slides: int
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream"
    brand_handle: str = "@curioncore"
    fallback_citation: str = ""


class ExportRequest(BaseModel):
    """Options for rendering final PNG/MP4 files."""

    include_reel: bool = False


def _save_project(project: ContentProject, drafts_dir: Path) -> Path:
    drafts_dir.mkdir(parents=True, exist_ok=True)
    path = drafts_dir / f"{project.project_id}.json"
    path.write_text(json.dumps(project.model_dump(mode="json"), indent=2), encoding="utf-8")
    return path


def _load_project(project_id: str, drafts_dir: Path) -> ContentProject:
    path = drafts_dir / f"{project_id}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found.")
    return ContentProject.model_validate_json(path.read_text(encoding="utf-8"))


def create_app(
    settings: Settings | None = None,
    llm_override: BaseLLMProvider | None = None,
) -> FastAPI:
    """Create and configure the local Design Studio FastAPI app."""
    cfg = settings or get_settings()
    cfg.ensure_directories()

    app = FastAPI(title="AI Research & Design Studio", version="0.1.0")
    app.mount("/exports", StaticFiles(directory=str(cfg.exports_dir)), name="exports")

    def get_llm() -> BaseLLMProvider:
        return llm_override or create_llm_provider(cfg)

    @app.get("/", response_class=HTMLResponse)
    def studio_home() -> str:
        html_path = STUDIO_TEMPLATES_DIR / "studio.html"
        return html_path.read_text(encoding="utf-8")

    @app.get("/api/config")
    def read_config() -> dict[str, str]:
        return {
            "brand_name": cfg.brand_name,
            "brand_handle": cfg.brand_handle,
            "theme": cfg.theme,
            "llm_provider": cfg.llm_provider,
        }

    @app.get("/api/sources/discover")
    def discover_sources(
        query: str = Query(default=""),
        provider: Literal[
            "curated",
            "scholar_all",
            "openalex_latest",
            "openalex",
            "semantic_scholar",
            "arxiv",
            "rss",
            "experiences",
        ] = Query(default="curated"),
        domain: str = Query(default="all"),
        sort_by: str = Query(default="relevance_score:desc"),
        page: int = Query(default=1, ge=1),
    ) -> dict[str, object]:
        notice = ""
        sources: list[SourceDocument] = []
        resolved_query, resolved_pillar = resolve_domain_query(query, domain)
        try:
            if provider == "scholar_all":
                sources = search_all_internet(
                    query,
                    domain=domain,
                    page=page,
                    sort_by=sort_by,
                    email=cfg.openalex_email,
                    limit=10,
                )
            elif provider == "openalex_latest":
                sources = search_scholar_openalex(
                    query,
                    domain=domain,
                    page=page,
                    sort_by=sort_by,
                    min_year=2024,
                    email=cfg.openalex_email,
                    limit=10,
                )
            elif provider == "openalex":
                sources = search_scholar_openalex(
                    query,
                    domain=domain,
                    page=page,
                    sort_by=sort_by,
                    email=cfg.openalex_email,
                    limit=10,
                )
            elif provider == "semantic_scholar":
                sources = search_semantic_scholar(
                    resolved_query,
                    limit=10,
                    page=page,
                    pillar=resolved_pillar or ContentPillar.COGNITIVE_PSYCHOLOGY,
                )
            elif provider == "arxiv":
                sources = fetch_arxiv_papers(
                    resolved_query,
                    limit=10,
                    page=page,
                    pillar=resolved_pillar or ContentPillar.COGNITIVE_PSYCHOLOGY,
                )
            elif provider == "rss":
                sources = fetch_rss_articles(limit=8)
            elif provider == "experiences":
                sources = list_experience_notes(cfg.experiences_dir)
            else:
                sources = list(CURATED_STUDIES) + list_experience_notes(cfg.experiences_dir)
        except Exception as exc:
            notice = f"Live fetch from {provider} failed ({exc}); showing curated offline studies."
            sources = list(CURATED_STUDIES) + list_experience_notes(cfg.experiences_dir)

        return {
            "sources": [s.model_dump(mode="json") for s in sources],
            "notice": notice,
            "resolved_query": resolved_query,
            "page": page,
        }

    @app.post("/api/projects/generate")
    def generate_project(req: GenerateRequest) -> dict[str, object]:
        if req.source is not None:
            source = req.source
        elif req.experience_input is not None:
            if not req.experience_input.title.strip() or not req.experience_input.story_text.strip():
                raise HTTPException(status_code=400, detail="Title and story text are required.")
            parsed_authors = [
                a.strip() for a in req.experience_input.authors.split(",") if a.strip()
            ]
            source = build_experience_source(
                title=req.experience_input.title,
                story_text=req.experience_input.story_text,
                pillar=req.experience_input.pillar,
                source_context=req.experience_input.source_context,
                reference_url=req.experience_input.reference_url,
                authors=parsed_authors,
                year=req.experience_input.year,
            )
        else:
            source = CURATED_STUDIES[0]

        llm = get_llm()
        writer = WriterAgent(llm)
        reviewer = ReviewAgent(llm)
        try:
            deck, reel, review = draft_and_review(
                writer,
                reviewer,
                source,
                monetization_goal=req.monetization_goal,
                angle_style=req.angle_style,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"AI generation failed: {exc}") from exc
        project = ContentProject(
            theme=req.theme,
            brand_handle=cfg.brand_handle,
            source=source,
            deck=deck,
            reel=reel,
            review=review,
        )
        _save_project(project, cfg.drafts_dir)
        return project.model_dump(mode="json")

    @app.get("/api/projects")
    def list_projects() -> dict[str, object]:
        items: list[dict[str, object]] = []
        for path in sorted(cfg.drafts_dir.glob("*.json"), reverse=True):
            try:
                proj = ContentProject.model_validate_json(path.read_text(encoding="utf-8"))
                items.append(
                    {
                        "project_id": proj.project_id,
                        "title": proj.deck.title,
                        "pillar": proj.deck.pillar.value,
                        "created_at": proj.created_at,
                    }
                )
            except Exception:
                continue
        return {"projects": items}

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str) -> dict[str, object]:
        return _load_project(project_id, cfg.drafts_dir).model_dump(mode="json")

    @app.put("/api/projects/{project_id}")
    def update_project(project_id: str, project: ContentProject) -> dict[str, object]:
        _load_project(project_id, cfg.drafts_dir)
        project.project_id = project_id
        reviewer = ReviewAgent(get_llm())
        issues = reviewer.check_deterministic(project.source, project.deck, project.reel)
        project.review = ReviewResult(
            approved=not any(i.severity == "error" for i in issues),
            issues=issues,
            summary="Validated after manual edits." if not issues else "Review notes updated.",
        )
        _save_project(project, cfg.drafts_dir)
        return project.model_dump(mode="json")

    @app.post("/api/projects/{project_id}/preview-slide", response_class=HTMLResponse)
    def preview_slide(project_id: str, req: PreviewSlideRequest) -> str:
        _load_project(project_id, cfg.drafts_dir)
        return render_slide_html(
            req.slide,
            total_slides=req.total_slides,
            theme_name=req.theme,
            brand_name=cfg.brand_name,
            brand_handle=req.brand_handle,
            fallback_citation=req.fallback_citation,
        )

    @app.post("/api/projects/{project_id}/export")
    def export_project_endpoint(project_id: str, req: ExportRequest) -> dict[str, object]:
        project = _load_project(project_id, cfg.drafts_dir)
        result = export_project(
            project,
            cfg.exports_dir,
            brand_name=cfg.brand_name,
            include_reel=req.include_reel,
        )
        rel_dir = result.export_dir.relative_to(cfg.exports_dir).as_posix()
        return {
            "export_dir": str(result.export_dir),
            "preview_url": f"/exports/{rel_dir}/preview.html",
            "slide_urls": [f"/exports/{rel_dir}/slides/{p.name}" for p in result.slide_paths],
            "reel_url": f"/exports/{rel_dir}/{result.reel_path.name}" if result.reel_path else None,
            "reel_note": result.reel_note,
        }

    return app
