"""Core Pydantic data models for sources, slides, reels, and projects."""

from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


class ContentPillar(str, Enum):
    MONEY_MATH = "money_math"
    BRAND_SECRETS = "brand_secrets"
    REAL_EXPERIENCES = "real_experiences"
    COGNITIVE_PSYCHOLOGY = "cognitive_psychology"


class SourceType(str, Enum):
    RESEARCH_PAPER = "research_paper"
    JOURNAL_ARTICLE = "journal_article"
    REAL_EXPERIENCE = "real_experience"
    BRAND_CASE_STUDY = "brand_case_study"


class MonetizationGoal(str, Enum):
    DM_LEAD_MAGNET = "dm_lead_magnet"
    DIGITAL_PRODUCT = "digital_product"
    AFFILIATE_OFFER = "affiliate_offer"
    SPONSOR_SPOTLIGHT = "sponsor_spotlight"


class SourceDocument(BaseModel):
    """Verified paper, article, or authentic real-experience input."""

    source_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    source_type: SourceType
    pillar: ContentPillar = ContentPillar.MONEY_MATH
    title: str
    authors: list[str] = Field(default_factory=list)
    publication: str
    year: int | None = None
    url_or_doi: str = ""
    abstract_or_excerpt: str
    citation_label: str

    @model_validator(mode="after")
    def ensure_citation_label(self) -> "SourceDocument":
        if not self.citation_label.strip():
            year_part = f" ({self.year})" if self.year else ""
            self.citation_label = f"{self.publication}{year_part}".strip()
        return self


class SlideChart(BaseModel):
    """Structured chart rendered inline as crisp SVG on carousel/reel cards."""

    chart_type: Literal["bar", "comparison", "timeline"] = "bar"
    title: str = ""
    labels: list[str]
    values: list[float]
    unit_prefix: str = ""
    unit_suffix: str = ""

    @model_validator(mode="after")
    def validate_series(self) -> "SlideChart":
        if len(self.labels) < 2 or len(self.labels) > 6:
            raise ValueError("Chart must have between 2 and 6 labels.")
        if len(self.labels) != len(self.values):
            raise ValueError("Chart labels and values must have equal length.")
        return self


class CarouselSlide(BaseModel):
    """Single 1080x1350 editorial slide."""

    slide_number: int
    role: Literal[
        "hook",
        "problem",
        "core_idea",
        "methodology",
        "results",
        "why_it_matters",
        "story_or_study",
        "mechanism",
        "chart",
        "lesson",
        "cta",
    ]
    kicker: str = ""
    headline: str
    paper_title: str = ""
    body: str
    bullet_points: list[str] = Field(default_factory=list)
    highlight_stat: str | None = None
    chart: SlideChart | None = None
    source_note: str | None = None


class CarouselDeck(BaseModel):
    """Full 6-8 slide carousel specification + social copy."""

    title: str
    pillar: ContentPillar
    monetization_goal: MonetizationGoal = MonetizationGoal.DM_LEAD_MAGNET
    slides: list[CarouselSlide]
    caption: str
    hashtags: list[str] = Field(default_factory=list)
    dm_keyword: str = "STUDY"
    cta_offer_text: str = ""


class ReelScene(BaseModel):
    """Single visual beat in a 1080x1920 narrated Reel."""

    scene_number: int
    kicker: str = ""
    headline: str
    subtext: str
    highlight_stat: str | None = None
    narration: str
    chart: SlideChart | None = None


class ReelScript(BaseModel):
    """Narration and visual scene plan for a 9:16 Reel."""

    hook_line: str
    voice_name: str = "en-US-AndrewNeural"
    scenes: list[ReelScene]
    source_note: str


class ReviewIssue(BaseModel):
    """Structured feedback produced by the Fact & Citation Reviewer."""

    severity: Literal["error", "warning"]
    location: str
    message: str


class ReviewResult(BaseModel):
    """Audit verdict returned by ReviewerAgent."""

    approved: bool
    issues: list[ReviewIssue] = Field(default_factory=list)
    summary: str = ""


class ContentProject(BaseModel):
    """Editable project saved in data/drafts/ and exported from the Studio."""

    project_id: str = Field(default_factory=lambda: uuid4().hex[:10])
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream"
    brand_handle: str = "@curioncore"
    source: SourceDocument
    deck: CarouselDeck
    reel: ReelScript
    review: ReviewResult | None = None
