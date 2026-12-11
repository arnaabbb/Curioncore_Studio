"""Pydantic data contracts for the standalone Mobile PWA."""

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
    source_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    source_type: SourceType = SourceType.RESEARCH_PAPER
    pillar: ContentPillar = ContentPillar.COGNITIVE_PSYCHOLOGY
    title: str
    authors: list[str] = Field(default_factory=list)
    publication: str = "Peer-Reviewed Journal"
    year: int | None = None
    url_or_doi: str = ""
    abstract_or_excerpt: str
    citation_label: str = ""

    @model_validator(mode="after")
    def ensure_citation_label(self) -> "SourceDocument":
        if not self.citation_label.strip():
            year_part = f" ({self.year})" if self.year else ""
            self.citation_label = f"{self.publication}{year_part}".strip()
        return self


class SlideChart(BaseModel):
    chart_type: Literal["bar", "comparison", "timeline"] = "bar"
    title: str = ""
    labels: list[str]
    values: list[float]
    unit_prefix: str = ""
    unit_suffix: str = ""

    @model_validator(mode="after")
    def validate_series(self) -> "SlideChart":
        if len(self.labels) < 2 or len(self.labels) > 6:
            raise ValueError("Chart must have 2 to 6 labels.")
        if len(self.labels) != len(self.values):
            raise ValueError("Chart labels and values must match.")
        return self


class CarouselSlide(BaseModel):
    slide_number: int
    role: Literal["hook", "problem", "core_idea", "methodology", "results", "why_it_matters"]
    kicker: str = ""
    headline: str
    paper_title: str = ""
    body: str
    bullet_points: list[str] = Field(default_factory=list)
    highlight_stat: str | None = None
    chart: SlideChart | None = None
    source_note: str | None = None


class CarouselDeck(BaseModel):
    title: str
    pillar: ContentPillar
    monetization_goal: MonetizationGoal = MonetizationGoal.DM_LEAD_MAGNET
    slides: list[CarouselSlide]
    caption: str
    hashtags: list[str] = Field(default_factory=list)
    dm_keyword: str = "STUDY"


class MobileProject(BaseModel):
    project_id: str = Field(default_factory=lambda: uuid4().hex[:10])
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream"
    brand_name: str = "CurionCore"
    brand_handle: str = "@curioncore"
    source: SourceDocument
    deck: CarouselDeck
