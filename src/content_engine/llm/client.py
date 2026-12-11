"""Unified $0 LLM client supporting Gemini Free Tier, Groq, Ollama, and Mock."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any

import httpx

from content_engine.config import Settings


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse JSON from raw LLM output, stripping markdown code fences if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


class BaseLLMProvider(ABC):
    """Abstract JSON-structured LLM provider."""

    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Generate a parsed JSON object from prompts."""


class GeminiProvider(BaseLLMProvider):
    """Google Gemini API free-tier REST client using JSON response mode."""

    FALLBACK_MODELS = (
        "gemini-3-flash-preview",
        "gemini-3.1-flash-lite-preview",
        "gemini-flash-latest",
        "gemini-3.1-flash-lite",
    )

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3-flash-preview",
        timeout: float = 45.0,
    ) -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini.")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def _candidate_models(self) -> list[str]:
        ordered = [self.model, *self.FALLBACK_MODELS]
        seen: set[str] = set()
        return [m for m in ordered if m and not (m in seen or seen.add(m))]

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.7,
                "responseMimeType": "application/json",
            },
        }
        last_error = ""
        data: dict[str, Any] | None = None

        with httpx.Client(timeout=self.timeout) as client:
            for model_name in self._candidate_models():
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model_name}:generateContent"
                )
                response = client.post(
                    url,
                    headers={"x-goog-api-key": self.api_key},
                    json=body,
                )
                if response.status_code in (404, 429, 503):
                    last_error = f"{model_name} HTTP {response.status_code}: {response.text[:250]}"
                    continue
                if response.is_error:
                    raise RuntimeError(
                        f"Gemini API error ({response.status_code}) on {model_name}: {response.text[:300]}"
                    )
                data = response.json()
                break

        if data is None:
            raise RuntimeError(f"All Gemini models failed. Last error: {last_error}")

        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError(f"Gemini returned no candidates: {data}")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(
            part.get("text", "")
            for part in parts
            if not part.get("thought", False)
        )
        return _extract_json_object(text)


class GroqProvider(BaseLLMProvider):
    """Groq free-tier OpenAI-compatible JSON client."""

    def __init__(
        self,
        api_key: str,
        model: str = "llama-3.3-70b-versatile",
        timeout: float = 45.0,
    ) -> None:
        if not api_key:
            raise ValueError("GROQ_API_KEY is required when LLM_PROVIDER=groq.")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        body = {
            "model": self.model,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(url, headers=headers, json=body)
            response.raise_for_status()
            data = response.json()

        text = data["choices"][0]["message"]["content"]
        return _extract_json_object(text)


class OllamaProvider(BaseLLMProvider):
    """Local Ollama REST client for 100% offline inference."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3.2",
        timeout: float = 90.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        url = f"{self.base_url}/api/chat"
        body = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(url, json=body)
            response.raise_for_status()
            data = response.json()

        return _extract_json_object(data["message"]["content"])


def _truncate_words(text: str, max_chars: int) -> str:
    """Truncate text cleanly at a word boundary without leaving trailing hyphens."""
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_chars:
        return cleaned
    cut = cleaned[:max_chars].rsplit(" ", 1)[0].rstrip(" -:,;")
    return cut or cleaned[:max_chars]


class MockProvider(BaseLLMProvider):
    """Deterministic offline provider that crafts clean, grounded drafts from source text."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        if "REVIEW_TASK" in system_prompt:
            return {
                "approved": True,
                "issues": [],
                "summary": "All claims trace cleanly to the supplied source document.",
            }

        payload = json.loads(user_prompt)
        source = payload["source"]
        title = source["title"]
        citation = source["citation_label"]
        excerpt = source["abstract_or_excerpt"]
        pillar = source.get("pillar", "money_math")
        authors = ", ".join(source.get("authors") or []) or source.get("publication", "Research Team")
        publication = source.get("publication", "Peer-Reviewed Journal")
        year = source.get("year") or "Documented"
        doi_or_url = source.get("url_or_doi") or "Source archived in Evidence Ledger"

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", excerpt) if s.strip()]
        s1 = sentences[0] if len(sentences) > 0 else excerpt[:220]
        s2 = sentences[1] if len(sentences) > 1 else s1
        s3 = sentences[2] if len(sentences) > 2 else s2
        s4 = sentences[3] if len(sentences) > 3 else s3

        stat_match = re.search(r"(\$\d[\d,.]*|\d+(?:\.\d+)?%|\b2x\b)", excerpt)
        found_stat = stat_match.group(1) if stat_match else None

        keyword_map = {
            "money_math": "MATH",
            "brand_secrets": "CASE",
            "real_experiences": "NOTES",
            "cognitive_psychology": "BIAS",
        }
        dm_keyword = keyword_map.get(pillar, "STUDY")

        return {
            "deck": {
                "title": title[:90],
                "pillar": pillar,
                "monetization_goal": payload.get("monetization_goal", "dm_lead_magnet"),
                "dm_keyword": dm_keyword,
                "cta_offer_text": f"Comment {dm_keyword} for the paper link & summary sheet.",
                "slides": [
                    {
                        "slide_number": 1,
                        "role": "hook",
                        "kicker": "01 · THE HOOK",
                        "headline": _truncate_words(title, 48),
                        "paper_title": title,
                        "body": _truncate_words(s1, 175),
                        "bullet_points": [
                            f"Authors: {authors}",
                            f"Published: {publication} ({year})",
                        ],
                        "highlight_stat": found_stat or "RESEARCH BRIEF",
                        "chart": None,
                        "source_note": citation,
                    },
                    {
                        "slide_number": 2,
                        "role": "problem",
                        "kicker": "02 · THE PROBLEM",
                        "headline": "Why researchers investigated this gap",
                        "body": _truncate_words(s1, 180),
                        "bullet_points": [
                            "Standard assumptions miss how people or buyers actually behave in practice.",
                            "Prior models overlooked emotional friction, pricing cues, or mental buckets.",
                        ],
                        "highlight_stat": None,
                        "chart": None,
                        "source_note": citation,
                    },
                    {
                        "slide_number": 3,
                        "role": "core_idea",
                        "kicker": "03 · THE CORE IDEA",
                        "headline": "The central mechanism behind the study",
                        "body": _truncate_words(s2, 190),
                        "bullet_points": [
                            _truncate_words(s3, 110),
                            "Simple rule: change the framing or friction and choices shift predictably.",
                        ],
                        "highlight_stat": found_stat,
                        "chart": None,
                        "source_note": citation,
                    },
                    {
                        "slide_number": 4,
                        "role": "methodology",
                        "kicker": "04 · HOW THEY DID IT",
                        "headline": "Study design, sample, and evaluation",
                        "body": _truncate_words(s2, 175),
                        "bullet_points": [
                            f"Source design: {publication} empirical / case evaluation.",
                            "Compared control baseline against treatment condition.",
                            "Measured behavioral shift and willingness-to-pay / choice delta.",
                        ],
                        "highlight_stat": None,
                        "chart": None,
                        "source_note": citation,
                    },
                    {
                        "slide_number": 5,
                        "role": "results",
                        "kicker": "05 · THE RESULTS",
                        "headline": "What the evidence actually proved",
                        "body": _truncate_words(s3, 165),
                        "bullet_points": [
                            _truncate_words(s4, 105),
                        ],
                        "highlight_stat": found_stat or "MEASURED SHIFT",
                        "chart": {
                            "chart_type": "comparison",
                            "title": "Baseline vs. Study Condition (Offline Preview)",
                            "labels": ["Control / Baseline", "Study Condition"],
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
                        "headline": "Real-world impact, limits, and source link",
                        "body": _truncate_words(s4, 170),
                        "bullet_points": [
                            "Application: audit pricing, habits, or financial defaults using this mechanism.",
                            "Offline Mock mode active — set LLM_PROVIDER=gemini in .env for full paper-specific AI.",
                            f"Paper / DOI: {doi_or_url}",
                        ],
                        "highlight_stat": f"COMMENT {dm_keyword}",
                        "chart": None,
                        "source_note": citation,
                    },
                ],
                "caption": (
                    f"{title}\n\n"
                    f"1. The Problem & Core Idea: {s1}\n"
                    f"2. Key Evidence: {s2}\n\n"
                    f"Save this breakdown and comment {dm_keyword} for the source link and summary sheet.\n\n"
                    f"Source: {citation}\n"
                    f"Link/DOI: {doi_or_url}\n"
                    "Educational content only — not personalized financial advice."
                ),
                "hashtags": [
                    "#researchbreakdown",
                    "#behavioraleconomics",
                    "#moneymath",
                    "#brandstrategy",
                    "#evidencebased",
                ],
            },
            "reel": {
                "hook_line": title[:80],
                "voice_name": "en-US-AndrewNeural",
                "source_note": citation,
                "scenes": [
                    {
                        "scene_number": 1,
                        "kicker": "01 · THE HOOK",
                        "headline": _truncate_words(title, 56),
                        "subtext": f"{authors} · {publication} ({year})",
                        "highlight_stat": found_stat or "RESEARCH",
                        "narration": _truncate_words(s1, 180),
                        "chart": None,
                    },
                    {
                        "scene_number": 2,
                        "kicker": "02 · CORE IDEA",
                        "headline": "Why previous assumptions broke down",
                        "subtext": _truncate_words(s2, 150),
                        "highlight_stat": None,
                        "narration": _truncate_words(s2, 190),
                        "chart": None,
                    },
                    {
                        "scene_number": 3,
                        "kicker": "03 · THE RESULTS",
                        "headline": "What the experiments proved",
                        "subtext": _truncate_words(s3, 150),
                        "highlight_stat": found_stat,
                        "narration": _truncate_words(s3, 190),
                        "chart": {
                            "chart_type": "comparison",
                            "title": "Control vs. Treatment",
                            "labels": ["Baseline", "Study Group"],
                            "values": [100, 62],
                            "unit_prefix": "",
                            "unit_suffix": "%",
                        },
                    },
                    {
                        "scene_number": 4,
                        "kicker": "04 · WHY IT MATTERS",
                        "headline": f"Comment {dm_keyword} for the paper link",
                        "subtext": f"DOI: {doi_or_url}",
                        "highlight_stat": dm_keyword,
                        "narration": f"Save this breakdown and comment {dm_keyword} to get the original research paper link.",
                        "chart": None,
                    },
                ],
            },
        }


def create_llm_provider(settings: Settings) -> BaseLLMProvider:
    """Instantiate the configured LLM provider."""
    provider = settings.llm_provider
    if provider == "gemini":
        return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    if provider == "groq":
        return GroqProvider(api_key=settings.groq_api_key, model=settings.groq_model)
    if provider == "ollama":
        return OllamaProvider(base_url=settings.ollama_base_url, model=settings.ollama_model)
    return MockProvider()
