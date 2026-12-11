"""FastAPI backend for the standalone CurionCore Mobile Android PWA."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import MobileSettings, get_mobile_settings
from app.llm import BaseMobileLLM, draft_carousel
from app.models import (
    CarouselSlide,
    ContentPillar,
    MobileProject,
    MonetizationGoal,
    SourceDocument,
    SourceType,
)
from app.renderer import (
    build_export_zip_bytes,
    export_project_pngs,
    generate_pwa_icons,
    render_slide_html,
)
from app.sources import (
    CURATED_STUDIES,
    fetch_arxiv_papers,
    fetch_rss_articles,
    resolve_domain_query,
    search_openalex,
    search_semantic_scholar,
)

APP_DIR = Path(__file__).parent
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"


class ExperienceOrPaperInput(BaseModel):
    title: str
    story_text: str
    source_context: str = "Personal Real Experience"
    authors: str = ""
    year: int | None = None
    reference_url: str = ""
    pillar: ContentPillar = ContentPillar.REAL_EXPERIENCES


class MobileGenerateRequest(BaseModel):
    source: SourceDocument | None = None
    custom_input: ExperienceOrPaperInput | None = None
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream"
    monetization_goal: MonetizationGoal = MonetizationGoal.DM_LEAD_MAGNET
    angle_style: str = "auto"
    api_key_override: str = ""


class PreviewSlideRequest(BaseModel):
    slide: CarouselSlide
    total_slides: int
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream"
    brand_handle: str = "@curioncore"
    fallback_citation: str = ""


def _save_project(project: MobileProject, drafts_dir: Path) -> None:
    drafts_dir.mkdir(parents=True, exist_ok=True)
    (drafts_dir / f"{project.project_id}.json").write_text(
        json.dumps(project.model_dump(mode="json"), indent=2),
        encoding="utf-8",
    )


def _load_project(project_id: str, drafts_dir: Path) -> MobileProject:
    path = drafts_dir / f"{project_id}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found.")
    return MobileProject.model_validate_json(path.read_text(encoding="utf-8"))


def _find_export_dir(project_id: str, exports_dir: Path) -> Path:
    matches = sorted(exports_dir.glob(f"{project_id}_*"))
    if not matches:
        raise HTTPException(status_code=404, detail="Export slides first before downloading ZIP.")
    return matches[-1]


def create_app(
    settings: MobileSettings | None = None,
    llm_override: BaseMobileLLM | None = None,
    skip_icon_gen: bool = False,
) -> FastAPI:
    cfg = settings or get_mobile_settings()
    cfg.ensure_directories()
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    if not skip_icon_gen:
        generate_pwa_icons(STATIC_DIR)

    app = FastAPI(title="CurionCore Mobile PWA", version="0.1.0")
    app.mount("/exports", StaticFiles(directory=str(cfg.exports_dir)), name="exports")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def mobile_home() -> str:
        return (TEMPLATES_DIR / "mobile.html").read_text(encoding="utf-8")

    @app.get("/manifest.webmanifest")
    def pwa_manifest() -> JSONResponse:
        manifest = {
            "name": f"{cfg.brand_name} Studio",
            "short_name": cfg.brand_name,
            "description": "Research-backed Instagram Carousel Studio",
            "start_url": "/",
            "display": "standalone",
            "background_color": "#F6F3EC",
            "theme_color": "#1B3B2E",
            "icons": [
                {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
                {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"},
            ],
        }
        return JSONResponse(manifest, media_type="application/manifest+json")

    @app.get("/sw.js")
    def service_worker() -> Response:
        js = """
const CACHE_NAME = 'curioncore-mobile-v1';
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(['/'])));
  self.skipWaiting();
});
self.addEventListener('activate', (e) => {
  e.waitUntil(self.clients.claim());
});
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET' || e.request.url.includes('/api/')) return;
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
""".strip()
        return Response(content=js, media_type="application/javascript")

    @app.get("/api/config")
    def read_config() -> dict[str, str]:
        has_server_key = bool(cfg.gemini_api_key)
        return {
            "brand_name": cfg.brand_name,
            "brand_handle": cfg.brand_handle,
            "theme": cfg.theme,
            "llm_provider": cfg.llm_provider,
            "has_server_key": "true" if has_server_key else "false",
        }

    @app.get("/api/sources/discover")
    def discover_sources(
        query: str = Query(default=""),
        provider: Literal["curated", "openalex", "semantic_scholar", "arxiv", "rss"] = Query(
            default="curated"
        ),
        domain: str = Query(default="all"),
        sort_by: str = Query(default="relevance_score:desc"),
        page: int = Query(default=1, ge=1),
    ) -> dict[str, object]:
        notice = ""
        sources: list[SourceDocument] = []
        resolved_query, _ = resolve_domain_query(query, domain)
        try:
            if provider == "openalex":
                sources = search_openalex(
                    query,
                    domain=domain,
                    page=page,
                    sort_by=sort_by,
                    email=cfg.openalex_email,
                    limit=10,
                )
            elif provider == "semantic_scholar":
                sources = search_semantic_scholar(query, domain=domain, page=page, limit=10)
            elif provider == "arxiv":
                sources = fetch_arxiv_papers(query, domain=domain, page=page, limit=8)
            elif provider == "rss":
                sources = fetch_rss_articles(limit=8)
            else:
                sources = list(CURATED_STUDIES)
        except Exception as exc:
            notice = f"Live fetch from {provider} failed ({exc}); showing curated studies."
            sources = list(CURATED_STUDIES)

        return {
            "sources": [s.model_dump(mode="json") for s in sources],
            "notice": notice,
            "resolved_query": resolved_query,
            "page": page,
        }

    @app.post("/api/projects/generate")
    def generate_project(req: MobileGenerateRequest) -> dict[str, object]:
        if req.source is not None:
            source = req.source
        elif req.custom_input is not None:
            if not req.custom_input.title.strip() or not req.custom_input.story_text.strip():
                raise HTTPException(status_code=400, detail="Title and text are required.")
            authors = [a.strip() for a in req.custom_input.authors.split(",") if a.strip()]
            source = SourceDocument(
                source_type=(
                    SourceType.RESEARCH_PAPER
                    if authors or req.custom_input.year
                    else SourceType.REAL_EXPERIENCE
                ),
                pillar=req.custom_input.pillar,
                title=req.custom_input.title.strip(),
                authors=authors,
                publication=req.custom_input.source_context.strip() or "CurionCore Note",
                year=req.custom_input.year,
                url_or_doi=req.custom_input.reference_url.strip(),
                abstract_or_excerpt=req.custom_input.story_text.strip(),
                citation_label="",
            )
        else:
            source = CURATED_STUDIES[0]

        try:
            deck = draft_carousel(
                source,
                cfg,
                monetization_goal=req.monetization_goal,
                angle_style=req.angle_style,
                api_key_override=req.api_key_override,
                llm_override=llm_override,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"AI generation failed: {exc}") from exc

        project = MobileProject(
            theme=req.theme,
            brand_name=cfg.brand_name,
            brand_handle=cfg.brand_handle,
            source=source,
            deck=deck,
        )
        _save_project(project, cfg.drafts_dir)
        return project.model_dump(mode="json")

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str) -> dict[str, object]:
        return _load_project(project_id, cfg.drafts_dir).model_dump(mode="json")

    @app.put("/api/projects/{project_id}")
    def update_project(project_id: str, project: MobileProject) -> dict[str, object]:
        _load_project(project_id, cfg.drafts_dir)
        project.project_id = project_id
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
    def export_slides(project_id: str) -> dict[str, object]:
        project = _load_project(project_id, cfg.drafts_dir)
        export_dir, slide_paths = export_project_pngs(project, cfg.exports_dir)
        rel_dir = export_dir.relative_to(cfg.exports_dir).as_posix()
        return {
            "project_id": project_id,
            "slide_urls": [f"/exports/{rel_dir}/slides/{p.name}" for p in slide_paths],
            "zip_url": f"/api/projects/{project_id}/download-zip",
            "caption_text": f"{project.deck.caption}\n\n{' '.join(project.deck.hashtags)}",
        }

    @app.get("/api/projects/{project_id}/download-zip")
    def download_zip(project_id: str) -> Response:
        export_dir = _find_export_dir(project_id, cfg.exports_dir)
        zip_bytes = build_export_zip_bytes(export_dir)
        filename = f"{export_dir.name}.zip"
        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return app
