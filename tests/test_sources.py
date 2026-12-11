"""Tests for OpenAlex, arXiv, RSS, and real-experience source loaders."""

from pathlib import Path

import httpx
import respx

from content_engine.models import ContentPillar, SourceType
from content_engine.sources.arxiv_rss import (
    ARXIV_API_URL,
    fetch_arxiv_papers,
    fetch_rss_articles,
)
from content_engine.sources.experiences import list_experience_notes
from content_engine.sources.openalex import (
    OPENALEX_WORKS_URL,
    reconstruct_abstract,
    search_openalex,
)
from content_engine.sources.scholar import (
    CROSSREF_WORKS_URL,
    SEMANTIC_SCHOLAR_URL,
    resolve_domain_query,
    search_crossref,
    search_semantic_scholar,
)


def test_reconstruct_abstract_orders_tokens() -> None:
    inverted = {"Behavior": [0], "follows": [1], "incentives.": [2]}
    assert reconstruct_abstract(inverted) == "Behavior follows incentives."
    assert reconstruct_abstract(None) == ""


@respx.mock
def test_search_openalex_parses_work() -> None:
    respx.get(OPENALEX_WORKS_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": "https://openalex.org/W123",
                        "doi": "https://doi.org/10.1234/example",
                        "display_name": "Default Options Shape Retirement Savings",
                        "publication_year": 2022,
                        "authorships": [{"author": {"display_name": "Jane Doe"}}],
                        "primary_location": {"source": {"display_name": "Quarterly Economics"}},
                        "abstract_inverted_index": {
                            "Automatic": [0],
                            "enrollment": [1],
                            "doubled": [2],
                            "participation.": [3],
                        },
                    }
                ]
            },
        )
    )

    docs = search_openalex("retirement savings", limit=1)
    assert len(docs) == 1
    assert docs[0].source_type == SourceType.RESEARCH_PAPER
    assert docs[0].abstract_or_excerpt == "Automatic enrollment doubled participation."
    assert "Doe (2022)" in docs[0].citation_label


@respx.mock
def test_fetch_arxiv_papers_parses_atom() -> None:
    atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2501.00001</id>
        <published>2025-01-10T00:00:00Z</published>
        <title>Household Liquidity Buffers</title>
        <summary>We study emergency savings across households.</summary>
        <author><name>Alex Smith</name></author>
      </entry>
    </feed>"""
    respx.get(ARXIV_API_URL).mock(return_value=httpx.Response(200, text=atom_xml))

    docs = fetch_arxiv_papers("liquidity", limit=1)
    assert len(docs) == 1
    assert docs[0].year == 2025
    assert docs[0].citation_label == "Smith (2025) · arXiv"


@respx.mock
def test_fetch_rss_articles_parses_feed() -> None:
    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Business Research Feed</title>
        <item>
          <title>Why Costco Keeps Hot Dogs at $1.50</title>
          <link>https://example.com/costco</link>
          <description>Loss-leader economics increase membership renewal.</description>
        </item>
      </channel>
    </rss>"""
    respx.get("https://example.com/feed.xml").mock(return_value=httpx.Response(200, text=rss_xml))

    docs = fetch_rss_articles("https://example.com/feed.xml", limit=2)
    assert len(docs) == 1
    assert docs[0].source_type == SourceType.JOURNAL_ARTICLE
    assert "Costco" in docs[0].title


def test_list_experience_notes_loads_markdown(tmp_path: Path) -> None:
    note = tmp_path / "my_note.md"
    note.write_text(
        "---\ntitle: Cash Envelope Test\npillar: real_experiences\ncontext: 30-Day Audit\n---\nSaved $200.",
        encoding="utf-8",
    )
    (tmp_path / "README.md").write_text("Ignore me", encoding="utf-8")

    docs = list_experience_notes(tmp_path)
    assert len(docs) == 1
    assert docs[0].pillar == ContentPillar.REAL_EXPERIENCES
    assert docs[0].title == "Cash Envelope Test"
    assert docs[0].abstract_or_excerpt == "Saved $200."


@respx.mock
def test_search_semantic_scholar_and_domain_presets() -> None:
    resolved_q, resolved_pillar = resolve_domain_query("", "neuroscience_habits")
    assert "dopamine" in resolved_q
    assert resolved_pillar == ContentPillar.COGNITIVE_PSYCHOLOGY

    respx.get(SEMANTIC_SCHOLAR_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "title": "Dopamine Dynamics in Habit Formation",
                        "abstract": "Midbrain neurons track reward prediction errors.",
                        "year": 2021,
                        "venue": "Nature Neuroscience",
                        "citationCount": 420,
                        "authors": [{"name": "Ada Lovelace"}],
                        "externalIds": {"DOI": "10.1000/neuro"},
                    }
                ]
            },
        )
    )
    docs = search_semantic_scholar("dopamine habit", limit=1, page=1)
    assert len(docs) == 1
    assert "Lovelace (2021)" in docs[0].citation_label
    assert "Cited by 420" in docs[0].abstract_or_excerpt


@respx.mock
def test_search_crossref_parses_fuzzy_title() -> None:
    respx.get(CROSSREF_WORKS_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "message": {
                    "items": [
                        {
                            "DOI": "10.1234/attn",
                            "title": ["Attention Is All You Need"],
                            "abstract": "<jats:p>Transformer architecture based solely on attention.</jats:p>",
                            "author": [{"given": "Ashish", "family": "Vaswani"}],
                            "container-title": ["NeurIPS"],
                            "published-print": {"date-parts": [[2017]]},
                        }
                    ]
                }
            },
        )
    )
    docs = search_crossref("ATtention is all you nned", limit=1)
    assert len(docs) == 1
    assert docs[0].title == "Attention Is All You Need"
    assert docs[0].url_or_doi == "https://doi.org/10.1234/attn"
    assert "Transformer architecture" in docs[0].abstract_or_excerpt
