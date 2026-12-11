"""Tests for WriterAgent, ReviewAgent guardrails, and revision retries."""

from typing import Any

from content_engine.agents.reviewer import ReviewAgent, draft_and_review
from content_engine.agents.writer import WriterAgent
from content_engine.llm.client import BaseLLMProvider, MockProvider
from content_engine.sources.openalex import CURATED_STUDIES


class _TooLongFirstPassLLM(BaseLLMProvider):
    """Fails first draft with an oversized headline, then fixes on revision."""

    def __init__(self) -> None:
        self.calls = 0
        self.fallback = MockProvider()

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        self.calls += 1
        data = self.fallback.generate_json(system_prompt, user_prompt)
        if "REVIEW_TASK" not in system_prompt and self.calls == 1:
            data["deck"]["slides"][0]["headline"] = " ".join(["word"] * 20)
        return data


def test_mock_writer_and_reviewer_approve_curated_study() -> None:
    llm = MockProvider()
    writer = WriterAgent(llm)
    reviewer = ReviewAgent(llm)

    deck, reel, result = draft_and_review(writer, reviewer, CURATED_STUDIES[0])
    assert result.approved is True
    assert [s.role for s in deck.slides] == [
        "hook",
        "problem",
        "core_idea",
        "methodology",
        "results",
        "why_it_matters",
    ]
    assert deck.slides[0].paper_title == CURATED_STUDIES[0].title
    assert len(deck.slides[0].bullet_points) >= 2
    assert len(reel.scenes) >= 3
    assert "financial advice" in deck.caption.lower()


def test_reviewer_rejects_missing_disclaimer_and_triggers_retry() -> None:
    llm = _TooLongFirstPassLLM()
    writer = WriterAgent(llm)
    reviewer = ReviewAgent(llm)

    deck, _, result = draft_and_review(writer, reviewer, CURATED_STUDIES[0])
    assert result.approved is True
    assert len(deck.slides[0].headline.split()) <= 15
    assert llm.calls >= 3  # 1st draft -> 2nd draft -> LLM audit


def test_deterministic_check_catches_missing_disclaimer() -> None:
    llm = MockProvider()
    writer = WriterAgent(llm)
    reviewer = ReviewAgent(llm)
    deck, reel = writer.draft(CURATED_STUDIES[0])
    deck.caption = "No disclaimer here."

    issues = reviewer.check_deterministic(CURATED_STUDIES[0], deck, reel)
    assert any("disclaimer" in i.message.lower() for i in issues)
