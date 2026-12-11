"""Fact, formatting, and citation grounding reviewer agent."""

from __future__ import annotations

import json

from content_engine.agents.writer import WriterAgent
from content_engine.llm.client import BaseLLMProvider
from content_engine.models import (
    CarouselDeck,
    ContentPillar,
    MonetizationGoal,
    ReelScript,
    ReviewIssue,
    ReviewResult,
    SourceDocument,
)

REVIEW_SYSTEM_PROMPT = """REVIEW_TASK: You are a strict editorial fact-checker.
Compare the drafted Instagram CarouselDeck and ReelScript against the SourceDocument abstract_or_excerpt.
Flag ONLY genuine factual distortions, invented statistics not present in the source, or missing attributions.
Note: Illustrative ratio charts explicitly labeled as illustrative or derived directly from source percentages are acceptable.

Return ONLY valid JSON:
{
  "approved": true | false,
  "issues": [
    {"severity": "error|warning", "location": "slide_2", "message": "Specific issue"}
  ],
  "summary": "Short verdict"
}"""


def _word_count(text: str) -> int:
    return len([tok for tok in text.split() if tok.strip()])


class ReviewAgent:
    """Runs deterministic layout/citation checks plus LLM source-grounding audit."""

    def __init__(self, llm: BaseLLMProvider) -> None:
        self.llm = llm

    def check_deterministic(
        self,
        source: SourceDocument,
        deck: CarouselDeck,
        reel: ReelScript,
    ) -> list[ReviewIssue]:
        """Verify slide counts, word budgets, disclaimers, and citation tags."""
        issues: list[ReviewIssue] = []

        if not (5 <= len(deck.slides) <= 9):
            issues.append(
                ReviewIssue(
                    severity="error",
                    location="deck.slides",
                    message=f"Carousel must have 5-9 slides (got {len(deck.slides)}).",
                )
            )

        for slide in deck.slides:
            if _word_count(slide.headline) > 16:
                issues.append(
                    ReviewIssue(
                        severity="error",
                        location=f"slide_{slide.slide_number}.headline",
                        message="Headline exceeds 16 words and risks overflowing the 1080x1350 card.",
                    )
                )
            total_body_words = _word_count(slide.body) + sum(
                _word_count(bp) for bp in slide.bullet_points
            )
            if total_body_words > 95:
                issues.append(
                    ReviewIssue(
                        severity="error",
                        location=f"slide_{slide.slide_number}.body",
                        message="Combined body and bullet text exceeds 95 words; trim for mobile readability.",
                    )
                )
            if not (slide.source_note or "").strip():
                issues.append(
                    ReviewIssue(
                        severity="error",
                        location=f"slide_{slide.slide_number}.source_note",
                        message="Slide is missing a source citation note.",
                    )
                )

        if not source.citation_label.strip():
            issues.append(
                ReviewIssue(
                    severity="error",
                    location="source.citation_label",
                    message="SourceDocument must carry a citation_label.",
                )
            )

        if deck.pillar == ContentPillar.MONEY_MATH:
            caption_lower = deck.caption.lower()
            if "not" not in caption_lower or "financial advice" not in caption_lower:
                issues.append(
                    ReviewIssue(
                        severity="error",
                        location="deck.caption",
                        message="Money Math posts must include an educational non-financial-advice disclaimer.",
                    )
                )

        if not deck.dm_keyword.strip():
            issues.append(
                ReviewIssue(
                    severity="warning",
                    location="deck.dm_keyword",
                    message="Consider setting a single-word dm_keyword for comment-to-DM CTAs.",
                )
            )

        if len(reel.scenes) < 3:
            issues.append(
                ReviewIssue(
                    severity="error",
                    location="reel.scenes",
                    message="Reel script must contain at least 3 visual scenes.",
                )
            )

        return issues

    def review(
        self,
        source: SourceDocument,
        deck: CarouselDeck,
        reel: ReelScript,
    ) -> ReviewResult:
        """Run deterministic checks followed by LLM grounding audit."""
        issues = self.check_deterministic(source, deck, reel)
        has_deterministic_errors = any(i.severity == "error" for i in issues)
        if has_deterministic_errors:
            return ReviewResult(
                approved=False,
                issues=issues,
                summary="Failed layout, citation, or compliance guardrails.",
            )

        payload = {
            "source": source.model_dump(mode="json"),
            "deck": deck.model_dump(mode="json"),
            "reel": reel.model_dump(mode="json"),
        }
        raw = self.llm.generate_json(REVIEW_SYSTEM_PROMPT, json.dumps(payload))
        llm_issues = [ReviewIssue.model_validate(item) for item in raw.get("issues", [])]
        combined = issues + llm_issues
        approved = bool(raw.get("approved", True)) and not any(
            i.severity == "error" for i in combined
        )
        return ReviewResult(
            approved=approved,
            issues=combined,
            summary=raw.get("summary") or ("Approved" if approved else "Needs revision"),
        )


def draft_and_review(
    writer: WriterAgent,
    reviewer: ReviewAgent,
    source: SourceDocument,
    *,
    monetization_goal: MonetizationGoal = MonetizationGoal.DM_LEAD_MAGNET,
    angle_style: str = "auto",
) -> tuple[CarouselDeck, ReelScript, ReviewResult]:
    """Draft content and allow up to one automatic revision pass if review fails."""
    deck, reel = writer.draft(
        source,
        monetization_goal=monetization_goal,
        angle_style=angle_style,
    )
    result = reviewer.review(source, deck, reel)
    if result.approved:
        return deck, reel, result

    feedback = "; ".join(f"{i.location}: {i.message}" for i in result.issues)
    deck, reel = writer.draft(
        source,
        monetization_goal=monetization_goal,
        angle_style=angle_style,
        revision_feedback=feedback,
    )
    result = reviewer.review(source, deck, reel)
    return deck, reel, result
