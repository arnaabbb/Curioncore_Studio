"""Free arXiv, RSS article, and manual real-experience source builders."""

from __future__ import annotations

import hashlib
import html
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import feedparser
import httpx

from content_engine.models import ContentPillar, SourceDocument, SourceType

ARXIV_API_URL = "https://export.arxiv.org/api/query"
DEFAULT_RSS_FEEDS = [
    ("The Conversation - Economy & Business", "https://theconversation.com/global/topics/business-14/articles.atom"),
    ("NBER New Working Papers", "https://www.nber.org/rss/new.xml"),
]


def fetch_arxiv_papers(
    query: str,
    *,
    limit: int = 8,
    page: int = 1,
    pillar: ContentPillar = ContentPillar.MONEY_MATH,
    timeout: float = 12.0,
) -> list[SourceDocument]:
    """Query arXiv neuroscience (q-bio.NC), cognitive/econ, and quantitative finance preprints."""
    search_query = f"(cat:q-bio.NC OR cat:q-fin.* OR cat:econ.* OR cat:cs.CY) AND all:{query}"
    start_idx = max(0, (page - 1) * limit)
    params = {
        "search_query": search_query,
        "start": start_idx,
        "max_results": limit,
        "sortBy": "relevance",
    }
    with httpx.Client(timeout=timeout) as client:
        response = client.get(ARXIV_API_URL, params=params)
        response.raise_for_status()

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(response.text)
    docs: list[SourceDocument] = []
    for entry in root.findall("atom:entry", ns):
        title = " ".join((entry.findtext("atom:title", default="", namespaces=ns)).split())
        summary = " ".join((entry.findtext("atom:summary", default="", namespaces=ns)).split())
        link = entry.findtext("atom:id", default="", namespaces=ns).strip()
        published = entry.findtext("atom:published", default="", namespaces=ns)
        year = int(published[:4]) if len(published) >= 4 and published[:4].isdigit() else None
        authors = [
            a.findtext("atom:name", default="", namespaces=ns).strip()
            for a in entry.findall("atom:author", ns)[:3]
        ]
        authors = [a for a in authors if a]
        if not title or not summary:
            continue

        short_id = hashlib.sha1((link or title).encode("utf-8")).hexdigest()[:10]
        first_author = authors[0].split()[-1] if authors else "arXiv"
        year_part = f" ({year})" if year else ""
        docs.append(
            SourceDocument(
                source_id=f"arxiv-{short_id}",
                source_type=SourceType.RESEARCH_PAPER,
                pillar=pillar,
                title=title,
                authors=authors,
                publication="arXiv Working Paper",
                year=year,
                url_or_doi=link,
                abstract_or_excerpt=summary[:1800],
                citation_label=f"{first_author}{year_part} · arXiv",
            )
        )
    return docs


def fetch_rss_articles(
    feed_url: str | None = None,
    *,
    publication_name: str | None = None,
    limit: int = 5,
    pillar: ContentPillar = ContentPillar.BRAND_SECRETS,
    timeout: float = 12.0,
) -> list[SourceDocument]:
    """Fetch public journal/business articles from an Atom/RSS feed."""
    target_url = feed_url or DEFAULT_RSS_FEEDS[0][1]
    pub_label = publication_name or DEFAULT_RSS_FEEDS[0][0]

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        response = client.get(target_url)
        response.raise_for_status()

    parsed = feedparser.parse(response.text)
    feed_title = parsed.feed.get("title") or pub_label
    docs: list[SourceDocument] = []
    for entry in parsed.entries[:limit]:
        title = html.unescape((entry.get("title") or "").strip())
        raw_summary = entry.get("summary") or entry.get("description") or ""
        summary = " ".join(re.sub(r"<[^>]+>", " ", html.unescape(raw_summary)).split())
        link = (entry.get("link") or "").strip()
        if not title or not summary:
            continue

        year: int | None = None
        if entry.get("published"):
            try:
                year = parsedate_to_datetime(entry["published"]).year
            except (TypeError, ValueError):
                year = None

        short_id = hashlib.sha1((link or title).encode("utf-8")).hexdigest()[:10]
        year_part = f" ({year})" if year else ""
        docs.append(
            SourceDocument(
                source_id=f"rss-{short_id}",
                source_type=SourceType.JOURNAL_ARTICLE,
                pillar=pillar,
                title=title,
                authors=[],
                publication=feed_title,
                year=year,
                url_or_doi=link,
                abstract_or_excerpt=summary[:1800],
                citation_label=f"{feed_title}{year_part}",
            )
        )
    return docs


def build_experience_source(
    *,
    title: str,
    story_text: str,
    pillar: ContentPillar = ContentPillar.REAL_EXPERIENCES,
    source_context: str = "Documented Real Experience",
    reference_url: str = "",
    authors: list[str] | None = None,
    year: int | None = None,
) -> SourceDocument:
    """Create a grounded SourceDocument from an authentic personal experience, article, or Google Scholar paper."""
    short_id = hashlib.sha1(f"{title}:{story_text[:80]}".encode("utf-8")).hexdigest()[:10]
    cleaned_authors = [a.strip() for a in (authors or []) if a.strip()]
    pub = source_context.strip() or "Documented Real Experience"
    year_part = f" ({year})" if year else ""
    first_author = cleaned_authors[0].split()[-1] if cleaned_authors else ""
    citation_label = (
        f"{first_author}{year_part} · {pub}" if first_author else f"{pub}{year_part}"
    )
    return SourceDocument(
        source_id=f"exp-{short_id}",
        source_type=(
            SourceType.RESEARCH_PAPER if cleaned_authors or year else SourceType.REAL_EXPERIENCE
        ),
        pillar=pillar,
        title=title.strip(),
        authors=cleaned_authors,
        publication=pub,
        year=year,
        url_or_doi=reference_url.strip(),
        abstract_or_excerpt=story_text.strip(),
        citation_label=citation_label,
    )
