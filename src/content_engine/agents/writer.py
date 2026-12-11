"""AI Writer Agent that turns verified sources into CarouselDecks and ReelScripts."""

from __future__ import annotations

import json

from content_engine.llm.client import BaseLLMProvider
from content_engine.models import (
    CarouselDeck,
    MonetizationGoal,
    ReelScript,
    SourceDocument,
)

WRITER_SYSTEM_PROMPT = """You are a senior scientific & business research editor for an Instagram publication modeled on Visual Capitalist, Harvard Business Review, and top research digests.

Transform ONE verified SourceDocument (a peer-reviewed paper, journal article, or documented real-world study) into BOTH:
1. An authoritative, deeply informative **6-slide Research Paper Carousel** ("deck") following the EXACT 6-slide structure below.
2. A tight, high-retention 4 to 6 scene narrated Instagram Reel ("reel").

EXACT 6-SLIDE RESEARCH PAPER FORMAT (REQUIRED):
- Slide 1 (role: "hook"):
  * kicker: "01 · THE HOOK"
  * headline: Punchy, shortened paper title or bold curiosity-gap hook question/finding (<= 14 words).
  * body: A compelling question, surprising finding, or bold statement that stops the scroll.
  * bullet_points: [ "Authors & Institution (or Publication)", "Published: <Year>" ]
  * highlight_stat: Short eye-catching badge (e.g. "2X LOSS AVERSION" or "+100% CARD SPEND").
- Slide 2 (role: "problem"):
  * kicker: "02 · THE PROBLEM"
  * headline: What gap or limitation motivated the researchers?
  * body: Explain the WHY behind the research in plain English.
  * bullet_points: 2–3 crisp points covering: what researchers wanted to solve, why it mattered, and what previous approaches missed.
- Slide 3 (role: "core_idea") — MOST IMPORTANT SLIDE:
  * kicker: "03 · THE CORE IDEA"
  * headline: Their central innovation or proposed mechanism.
  * body: Explain the main concept in simple, memorable language without jargon overload.
  * bullet_points: 2–3 crisp points breaking down how the idea works step-by-step.
- Slide 4 (role: "methodology"):
  * kicker: "04 · HOW THEY DID IT"
  * headline: How the researchers tested their idea.
  * body: Summarize the study design or model cleanly.
  * bullet_points: 3 crisp points covering: (1) Methodology / architecture / experimental setup, (2) Dataset / sample / participants, (3) Comparison / evaluation metric used.
- Slide 5 (role: "results"):
  * kicker: "05 · THE RESULTS (EVIDENCE)"
  * headline: What the experiments actually proved.
  * body: Key findings and comparison against previous methods/baseline.
  * highlight_stat: Key quantitative delta from the source.
  * chart: Meaningful 2–4 bar comparison chart grounded in the source numbers (or clearly labeled relative comparison if conceptual).
  * bullet_points: 2 crisp takeaway numbers/comparisons.
- Slide 6 (role: "why_it_matters"):
  * kicker: "06 · WHY IT MATTERS"
  * headline: Real-world impact, limits, and what comes next.
  * body: What changed because of this research + real-world applications.
  * bullet_points: 3 crisp points covering: (1) Real-world application, (2) Limitations or open questions, (3) Original DOI / Source URL + CTA (e.g., "Comment STUDY for the paper link & summary").

GROUNDING & ANTI-FILLER RULES:
- NEVER invent statistics, sample sizes, or metrics absent from SourceDocument.abstract_or_excerpt (state clearly if the abstract omits exact sample size).
- NEVER write generic filler ("strip away the hype", "behind the result"). Be concrete, educational, and distinct to this paper.
- Keep each slide scannable on mobile (1080x1350): headline <= 14 words, body 18–45 words, each bullet <= 18 words.
- Include source.citation_label in every slide's source_note, and include source.url_or_doi on Slide 6.
- For money_math or financial topics, include "Educational content only — not personalized financial advice." at the end of caption.

Return ONLY valid JSON matching this schema:
{
  "deck": {
    "title": "string",
    "pillar": "money_math|brand_secrets|real_experiences|cognitive_psychology",
    "monetization_goal": "dm_lead_magnet|digital_product|affiliate_offer|sponsor_spotlight",
    "dm_keyword": "SINGLEWORD",
    "cta_offer_text": "string",
    "slides": [
      {
        "slide_number": 1,
        "role": "hook|problem|core_idea|methodology|results|why_it_matters",
        "kicker": "01 · THE HOOK",
        "headline": "string",
        "body": "string",
        "bullet_points": ["point 1", "point 2"],
        "highlight_stat": "string or null",
        "chart": {
          "chart_type": "bar|comparison|timeline",
          "title": "string",
          "labels": ["A", "B"],
          "values": [10, 20],
          "unit_prefix": "",
          "unit_suffix": "%"
        } | null,
        "source_note": "string"
      }
    ],
    "caption": "string",
    "hashtags": ["#tag1", "#tag2"]
  },
  "reel": {
    "hook_line": "string",
    "voice_name": "en-US-AndrewNeural",
    "source_note": "string",
    "scenes": [
      {
        "scene_number": 1,
        "kicker": "SHORT LABEL",
        "headline": "string",
        "subtext": "string",
        "highlight_stat": "string or null",
        "narration": "Spoken voiceover sentence (15-32 words)",
        "chart": null
      }
    ]
  }
}"""


class WriterAgent:
    """Drafts editorial Carousels and Reels grounded in a SourceDocument."""

    def __init__(self, llm: BaseLLMProvider) -> None:
        self.llm = llm

    def draft(
        self,
        source: SourceDocument,
        *,
        monetization_goal: MonetizationGoal = MonetizationGoal.DM_LEAD_MAGNET,
        angle_style: str = "auto",
        revision_feedback: str = "",
    ) -> tuple[CarouselDeck, ReelScript]:
        """Generate a CarouselDeck and ReelScript for the given source."""
        payload = {
            "source": source.model_dump(mode="json"),
            "monetization_goal": monetization_goal.value,
            "angle_style": angle_style,
            "revision_feedback": revision_feedback,
        }
        raw = self.llm.generate_json(WRITER_SYSTEM_PROMPT, json.dumps(payload))
        deck = CarouselDeck.model_validate(raw["deck"])
        reel = ReelScript.model_validate(raw["reel"])

        # Normalize sequential numbering and guarantee Slide 1 paper_title + citations.
        for idx, slide in enumerate(deck.slides, start=1):
            slide.slide_number = idx
            if idx == 1 and not slide.paper_title.strip():
                slide.paper_title = source.title
            if not slide.source_note:
                slide.source_note = source.citation_label

        for idx, scene in enumerate(reel.scenes, start=1):
            scene.scene_number = idx
        if not reel.source_note:
            reel.source_note = source.citation_label

        return deck, reel
