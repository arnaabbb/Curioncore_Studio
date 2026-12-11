"""Gemini 3 + Mock AI writer for the standalone CurionCore Mobile PWA."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any

import httpx

from app.config import MobileSettings
from app.models import CarouselDeck, MonetizationGoal, SourceDocument

WRITER_SYSTEM_PROMPT = """You are a senior scientific & business research editor for CurionCore (@curioncore).
Transform ONE verified SourceDocument into an authoritative, deeply informative 6-slide Instagram Carousel ("deck").

EXACT 6-SLIDE RESEARCH PAPER FORMAT:
- Slide 1 (role: "hook"):
  * kicker: "01 · THE HOOK"
  * headline: Bold, curiosity-gap hook headline (<= 14 words).
  * paper_title: Exact (or lightly shortened) original paper title.
  * body: Surprising finding or compelling question (18-40 words).
  * bullet_points: ["Authors & Institution", "Published: <Year>"]
  * highlight_stat: Short eye-catching badge.
- Slide 2 (role: "problem"):
  * kicker: "02 · THE PROBLEM"
  * headline: What gap motivated the researchers?
  * body: Explain the WHY behind the research cleanly.
  * bullet_points: 2-3 crisp bullets on problem, importance, and prior limits.
- Slide 3 (role: "core_idea"):
  * kicker: "03 · THE CORE IDEA"
  * headline: Central innovation or mechanism.
  * body: Explain the main concept in simple language without jargon overload.
  * bullet_points: 2-3 bullets showing how it works.
- Slide 4 (role: "methodology"):
  * kicker: "04 · HOW THEY DID IT"
  * headline: How researchers tested the idea.
  * body: Summarize study design or model.
  * bullet_points: 3 bullets: methodology/model, dataset/sample, and evaluation metric.
- Slide 5 (role: "results"):
  * kicker: "05 · THE RESULTS (EVIDENCE)"
  * headline: What experiments actually proved.
  * body: Key findings vs baseline.
  * chart: Meaningful 2-4 bar comparison grounded in source numbers.
  * bullet_points: 2 key numerical takeaways.
- Slide 6 (role: "why_it_matters"):
  * kicker: "06 · WHY IT MATTERS"
  * headline: Real-world impact, limits, and source link.
  * body: Practical real-world application.
  * bullet_points: 3 bullets: application, limitations/open questions, and DOI/source link + CTA.

GROUNDING RULES: Never fabricate statistics. Cite source.citation_label in every slide.source_note.
For money_math posts, end caption with "Educational content only — not personalized financial advice."

Return ONLY valid JSON:
{
  "deck": {
    "title": "string",
    "pillar": "money_math|brand_secrets|real_experiences|cognitive_psychology",
    "monetization_goal": "dm_lead_magnet|digital_product|affiliate_offer|sponsor_spotlight",
    "dm_keyword": "STUDY",
    "slides": [
      {
        "slide_number": 1,
        "role": "hook|problem|core_idea|methodology|results|why_it_matters",
        "kicker": "string",
        "headline": "string",
        "paper_title": "string",
        "body": "string",
        "bullet_points": ["string"],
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
    "hashtags": ["#curioncore", "#research"]
  }
}"""


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def _truncate_words(text: str, max_chars: int) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_chars:
        return cleaned
    cut = cleaned[:max_chars].rsplit(" ", 1)[0].rstrip(" -:,;")
    return cut or cleaned[:max_chars]


class BaseMobileLLM(ABC):
    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Generate structured JSON."""


class GeminiMobileLLM(BaseMobileLLM):
    FALLBACK_MODELS = (
        "gemini-3-flash-preview",
        "gemini-3.1-flash-lite-preview",
        "gemini-flash-latest",
        "gemini-3.1-flash-lite",
    )

    def __init__(self, api_key: str, model: str = "gemini-3-flash-preview") -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when using Gemini.")
        self.api_key = api_key
        self.model = model

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
        }
        ordered = [self.model, *self.FALLBACK_MODELS]
        candidates_models = list(dict.fromkeys(m for m in ordered if m))
        last_err = ""
        data: dict[str, Any] | None = None

        with httpx.Client(timeout=45.0) as client:
            for model_name in candidates_models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                resp = client.post(url, headers={"x-goog-api-key": self.api_key}, json=body)
                if resp.status_code in (404, 429, 503):
                    last_err = f"{model_name} HTTP {resp.status_code}"
                    continue
                if resp.is_error:
                    raise RuntimeError(f"Gemini error ({resp.status_code}): {resp.text[:250]}")
                data = resp.json()
                break

        if data is None:
            raise RuntimeError(f"All Gemini models unavailable ({last_err}).")
        parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts if not p.get("thought", False))
        return _extract_json_object(text)


class MockMobileLLM(BaseMobileLLM):
    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        payload = json.loads(user_prompt)
        source = payload["source"]
        title = source["title"]
        citation = source["citation_label"]
        excerpt = source["abstract_or_excerpt"]
        pillar = source.get("pillar", "cognitive_psychology")
        authors = ", ".join(source.get("authors") or []) or source.get("publication", "Research Team")
        pub = source.get("publication", "Peer-Reviewed Journal")
        year = source.get("year") or "Documented"
        doi = source.get("url_or_doi") or "Archived in CurionCore"
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", excerpt) if s.strip()]
        s1 = sentences[0] if len(sentences) > 0 else excerpt[:200]
        s2 = sentences[1] if len(sentences) > 1 else s1
        s3 = sentences[2] if len(sentences) > 2 else s2
        s4 = sentences[3] if len(sentences) > 3 else s3
        stat_m = re.search(r"(\$\d[\d,.]*|\d+(?:\.\d+)?%|\b2x\b)", excerpt)
        found_stat = stat_m.group(1) if stat_m else "RESEARCH BRIEF"

        return {
            "deck": {
                "title": title[:90],
                "pillar": pillar,
                "monetization_goal": payload.get("monetization_goal", "dm_lead_magnet"),
                "dm_keyword": "STUDY",
                "slides": [
                    {
                        "slide_number": 1,
                        "role": "hook",
                        "kicker": "01 · THE HOOK",
                        "headline": _truncate_words(title, 48),
                        "paper_title": title,
                        "body": _truncate_words(s1, 175),
                        "bullet_points": [f"Authors: {authors}", f"Published: {pub} ({year})"],
                        "highlight_stat": found_stat,
                        "chart": None,
                        "source_note": citation,
                    },
                    {
                        "slide_number": 2,
                        "role": "problem",
                        "kicker": "02 · THE PROBLEM",
                        "headline": "Why researchers investigated this gap",
                        "paper_title": "",
                        "body": _truncate_words(s1, 175),
                        "bullet_points": [
                            "Standard models overlooked real cognitive and emotional friction.",
                            "Understanding the baseline behavior helps prevent costly mistakes.",
                        ],
                        "highlight_stat": None,
                        "chart": None,
                        "source_note": citation,
                    },
                    {
                        "slide_number": 3,
                        "role": "core_idea",
                        "kicker": "03 · THE CORE IDEA",
                        "headline": "The core mechanism proposed in the study",
                        "paper_title": "",
                        "body": _truncate_words(s2, 185),
                        "bullet_points": [
                            _truncate_words(s3, 110),
                            "Small framing or cue changes shift human decisions predictably.",
                        ],
                        "highlight_stat": found_stat,
                        "chart": None,
                        "source_note": citation,
                    },
                    {
                        "slide_number": 4,
                        "role": "methodology",
                        "kicker": "04 · HOW THEY DID IT",
                        "headline": "Experimental setup and evaluation",
                        "paper_title": "",
                        "body": _truncate_words(s2, 175),
                        "bullet_points": [
                            f"Study context: {pub}",
                            "Compared control group against treatment condition.",
                            "Measured behavioral shift and choice delta.",
                        ],
                        "highlight_stat": None,
                        "chart": None,
                        "source_note": citation,
                    },
                    {
                        "slide_number": 5,
                        "role": "results",
                        "kicker": "05 · THE RESULTS (EVIDENCE)",
                        "headline": "What the experiments actually proved",
                        "paper_title": "",
                        "body": _truncate_words(s3, 165),
                        "bullet_points": [_truncate_words(s4, 110)],
                        "highlight_stat": found_stat,
                        "chart": {
                            "chart_type": "comparison",
                            "title": "Baseline vs. Study Condition (Offline Preview)",
                            "labels": ["Control", "Study Group"],
                            "values": [100, 62],
                            "unit_prefix": "",
                            "unit_suffix": "%",
                        },
                        "source_note": citation,
                    },
                    {
                        "slide_number": 6,
                        "role": "why_it_matters",
                        "kicker": "06 · WHY IT MATTERS",
                        "headline": "Real-world impact and source link",
                        "paper_title": "",
                        "body": _truncate_words(s4, 165),
                        "bullet_points": [
                            "Apply this insight when auditing habits, budgets, or pricing.",
                            f"Paper / DOI: {doi}",
                        ],
                        "highlight_stat": "COMMENT STUDY",
                        "chart": None,
                        "source_note": citation,
                    },
                ],
                "caption": (
                    f"{title}\n\n{s1}\n\n"
                    f"Save this and comment STUDY for the link.\nSource: {citation}\n"
                    "Educational content only — not personalized financial advice."
                ),
                "hashtags": ["#curioncore", "#psychology", "#neuroscience", "#research"],
            }
        }


def draft_carousel(
    source: SourceDocument,
    settings: MobileSettings,
    *,
    monetization_goal: MonetizationGoal = MonetizationGoal.DM_LEAD_MAGNET,
    angle_style: str = "auto",
    api_key_override: str = "",
    llm_override: BaseMobileLLM | None = None,
) -> CarouselDeck:
    """Draft a 6-slide research deck using Gemini or Mock fallback."""
    if llm_override is not None:
        llm = llm_override
    elif api_key_override.strip():
        llm = GeminiMobileLLM(api_key=api_key_override.strip(), model=settings.gemini_model)
    elif settings.llm_provider == "gemini" and settings.gemini_api_key:
        llm = GeminiMobileLLM(api_key=settings.gemini_api_key, model=settings.gemini_model)
    else:
        llm = MockMobileLLM()

    payload = {
        "source": source.model_dump(mode="json"),
        "monetization_goal": monetization_goal.value,
        "angle_style": angle_style,
    }
    raw = llm.generate_json(WRITER_SYSTEM_PROMPT, json.dumps(payload))
    deck = CarouselDeck.model_validate(raw["deck"])
    for idx, slide in enumerate(deck.slides, start=1):
        slide.slide_number = idx
        if idx == 1 and not slide.paper_title.strip():
            slide.paper_title = source.title
        if not slide.source_note:
            slide.source_note = source.citation_label
    return deck
