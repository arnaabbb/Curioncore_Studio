"""Free scholarly & real-experience discovery for the CurionCore Mobile PWA."""

from __future__ import annotations

import hashlib
import html
import re
import xml.etree.ElementTree as ET

import feedparser
import httpx

from app.models import ContentPillar, SourceDocument, SourceType

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
ARXIV_API_URL = "https://export.arxiv.org/api/query"
DEFAULT_RSS_URL = "https://theconversation.com/global/topics/business-14/articles.atom"

DOMAIN_PRESETS: dict[str, tuple[str, ContentPillar]] = {
    "psychology_cognition": (
        "cognitive bias decision making psychology heuristic",
        ContentPillar.COGNITIVE_PSYCHOLOGY,
    ),
    "neuroscience_habits": (
        "neuroscience dopamine habit formation prefrontal cortex behavior",
        ContentPillar.COGNITIVE_PSYCHOLOGY,
    ),
    "behavior_patterns": (
        "human behavior patterns self control willpower procrastination",
        ContentPillar.COGNITIVE_PSYCHOLOGY,
    ),
    "money_math": (
        "behavioral economics household finance spending saving",
        ContentPillar.MONEY_MATH,
    ),
    "brand_strategy": (
        "consumer psychology pricing strategy brand loyalty marketing",
        ContentPillar.BRAND_SECRETS,
    ),
}

CURATED_STUDIES: list[SourceDocument] = [
    SourceDocument(
        source_id="curated-dopamine-prediction",
        source_type=SourceType.RESEARCH_PAPER,
        pillar=ContentPillar.COGNITIVE_PSYCHOLOGY,
        title="A Neural Substrate of Prediction and Reward: Why Dopamine Spikes on Anticipation, Not Outcome",
        authors=["Wolfram Schultz", "Peter Dayan", "P. Read Montague"],
        publication="Science",
        year=1997,
        url_or_doi="https://doi.org/10.1126/science.275.5306.1593",
        abstract_or_excerpt=(
            "Neuroscience recordings of midbrain dopamine neurons revealed that dopamine does not simply "
            "signal pleasure—it encodes reward prediction error. Once a cue predicts a reward, dopamine "
            "shifts forward to the cue itself, while an expected reward produces zero extra spike and a "
            "missing reward drops dopamine below baseline."
        ),
        citation_label="Schultz, Dayan & Montague (1997) · Science",
    ),
    SourceDocument(
        source_id="curated-pain-of-paying",
        source_type=SourceType.RESEARCH_PAPER,
        pillar=ContentPillar.MONEY_MATH,
        title="Always Leave Home Without It: How Credit Cards Inflate Willingness to Pay by Up to 100%",
        authors=["Drazen Prelec", "Duncan Simester"],
        publication="Marketing Letters (MIT Sloan)",
        year=2001,
        url_or_doi="https://doi.org/10.1023/A:1008196717017",
        abstract_or_excerpt=(
            "MIT Sloan researchers ran sealed-bid auctions for sold-out sports tickets and gift certificates. "
            "Half of MBA participants paid cash within 24 hours; half paid by credit card. Credit-card bidders "
            "offered up to 100% more ($60.64 vs $28.51) because cards decouple purchase pleasure from immediate pain of paying."
        ),
        citation_label="Prelec & Simester (2001) · Marketing Letters",
    ),
    SourceDocument(
        source_id="curated-decoy-pricing",
        source_type=SourceType.BRAND_CASE_STUDY,
        pillar=ContentPillar.BRAND_SECRETS,
        title="The Decoy Effect: How Adding an Inferior Tier Lifts Premium Sales by 20% to 40%",
        authors=["Joel Huber", "John W. Payne", "Christopher Puto"],
        publication="Journal of Consumer Research",
        year=1982,
        url_or_doi="https://doi.org/10.1086/208899",
        abstract_or_excerpt=(
            "Introducing a third asymmetrically dominated decoy option—priced nearly as high as the premium option "
            "but clearly worse—causes buyers to pivot toward the premium plan, lifting high-margin choice by 20% to 40%."
        ),
        citation_label="Huber, Payne & Puto (1982) · J. Consumer Research",
    ),
    SourceDocument(
        source_id="curated-habit-loops",
        source_type=SourceType.RESEARCH_PAPER,
        pillar=ContentPillar.COGNITIVE_PSYCHOLOGY,
        title="A New Look at Habits and the Habitual Mind: Why ~43% of Daily Actions Run on Autopilot",
        authors=["Wendy Wood", "David T. Neal"],
        publication="Psychological Review",
        year=2007,
        url_or_doi="https://doi.org/10.1037/0033-295X.114.4.843",
        abstract_or_excerpt=(
            "Diary studies show roughly 43% of everyday behaviors repeat in the same context without conscious deliberation. "
            "Changing environmental cues—not relying on willpower—breaks stubborn behavior loops."
        ),
        citation_label="Wood & Neal (2007) · Psychological Review",
    ),
]


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index:
        return ""
    positioned = [
        (pos, word)
        for word, positions in inverted_index.items()
        for pos in positions
    ]
    positioned.sort(key=lambda item: item[0])
    return " ".join(word for _, word in positioned).strip()


def resolve_domain_query(query: str, domain: str) -> tuple[str, ContentPillar | None]:
    cleaned = query.strip()
    if domain in DOMAIN_PRESETS:
        preset_query, preset_pillar = DOMAIN_PRESETS[domain]
        return cleaned or preset_query, preset_pillar
    return cleaned or "cognitive psychology decision making", None


def search_openalex(
    query: str,
    *,
    domain: str = "all",
    page: int = 1,
    sort_by: str = "relevance_score:desc",
    email: str = "",
    limit: int = 10,
    timeout: float = 12.0,
) -> list[SourceDocument]:
    resolved_query, pillar = resolve_domain_query(query, domain)
    allowed_sorts = {"relevance_score:desc", "cited_by_count:desc", "publication_year:desc"}
    params: dict[str, str | int] = {
        "search": resolved_query,
        "filter": "has_abstract:true,language:en,type:article|preprint|book-chapter",
        "sort": sort_by if sort_by in allowed_sorts else "relevance_score:desc",
        "page": max(1, page),
        "per-page": limit,
    }
    if email:
        params["mailto"] = email

    with httpx.Client(timeout=timeout) as client:
        resp = client.get(OPENALEX_WORKS_URL, params=params)
        resp.raise_for_status()
        payload = resp.json()

    docs: list[SourceDocument] = []
    for work in payload.get("results", []):
        abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
        if not abstract:
            continue
        title = (work.get("display_name") or work.get("title") or "Untitled Study").strip()
        year = work.get("publication_year")
        authors = [
            a.get("author", {}).get("display_name", "")
            for a in work.get("authorships", [])[:3]
            if a.get("author", {}).get("display_name")
        ]
        source_info = (work.get("primary_location") or {}).get("source") or {}
        publication = source_info.get("display_name") or "Peer-Reviewed Journal"
        url = work.get("doi") or work.get("id") or ""
        cited_by = work.get("cited_by_count")
        excerpt = abstract[:2800]
        if isinstance(cited_by, int) and cited_by > 0:
            excerpt = f"{excerpt} (Cited by {cited_by:,} academic works.)"
        first_author = authors[0].split()[-1] if authors else publication
        year_part = f" ({year})" if year else ""
        short_id = hashlib.sha1((url or title).encode("utf-8")).hexdigest()[:10]
        docs.append(
            SourceDocument(
                source_id=f"oa-{short_id}",
                source_type=SourceType.RESEARCH_PAPER,
                pillar=pillar or ContentPillar.COGNITIVE_PSYCHOLOGY,
                title=title,
                authors=authors,
                publication=publication,
                year=year,
                url_or_doi=url,
                abstract_or_excerpt=excerpt,
                citation_label=f"{first_author}{year_part} · {publication}",
            )
        )
    return docs


def search_semantic_scholar(
    query: str,
    *,
    domain: str = "all",
    page: int = 1,
    limit: int = 10,
    timeout: float = 10.0,
) -> list[SourceDocument]:
    resolved_query, pillar = resolve_domain_query(query, domain)
    params = {
        "query": resolved_query,
        "offset": max(0, (page - 1) * limit),
        "limit": limit,
        "fields": "title,abstract,year,venue,citationCount,authors,url,externalIds",
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(SEMANTIC_SCHOLAR_URL, params=params)
        resp.raise_for_status()
        payload = resp.json()

    docs: list[SourceDocument] = []
    for paper in payload.get("data", []):
        abstract = (paper.get("abstract") or "").strip()
        title = (paper.get("title") or "").strip()
        if not abstract or not title:
            continue
        year = paper.get("year")
        authors = [a.get("name", "") for a in (paper.get("authors") or [])[:3] if a.get("name")]
        publication = (paper.get("venue") or "").strip() or "Peer-Reviewed Research"
        ext = paper.get("externalIds") or {}
        url = f"https://doi.org/{ext['DOI']}" if ext.get("DOI") else (paper.get("url") or "")
        first_author = authors[0].split()[-1] if authors else publication
        year_part = f" ({year})" if year else ""
        short_id = hashlib.sha1((url or title).encode("utf-8")).hexdigest()[:10]
        docs.append(
            SourceDocument(
                source_id=f"s2-{short_id}",
                source_type=SourceType.RESEARCH_PAPER,
                pillar=pillar or ContentPillar.COGNITIVE_PSYCHOLOGY,
                title=title,
                authors=authors,
                publication=publication,
                year=year,
                url_or_doi=url,
                abstract_or_excerpt=abstract[:2800],
                citation_label=f"{first_author}{year_part} · {publication}",
            )
        )
    return docs


def fetch_arxiv_papers(
    query: str,
    *,
    domain: str = "all",
    page: int = 1,
    limit: int = 8,
    timeout: float = 12.0,
) -> list[SourceDocument]:
    resolved_query, pillar = resolve_domain_query(query, domain)
    params = {
        "search_query": f"(cat:q-bio.NC OR cat:q-fin.* OR cat:econ.*) AND all:{resolved_query}",
        "start": max(0, (page - 1) * limit),
        "max_results": limit,
        "sortBy": "relevance",
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(ARXIV_API_URL, params=params)
        resp.raise_for_status()

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(resp.text)
    docs: list[SourceDocument] = []
    for entry in root.findall("atom:entry", ns):
        title = " ".join(entry.findtext("atom:title", default="", namespaces=ns).split())
        summary = " ".join(entry.findtext("atom:summary", default="", namespaces=ns).split())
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
        first_author = authors[0].split()[-1] if authors else "arXiv"
        year_part = f" ({year})" if year else ""
        short_id = hashlib.sha1((link or title).encode("utf-8")).hexdigest()[:10]
        docs.append(
            SourceDocument(
                source_id=f"arxiv-{short_id}",
                source_type=SourceType.RESEARCH_PAPER,
                pillar=pillar or ContentPillar.COGNITIVE_PSYCHOLOGY,
                title=title,
                authors=authors,
                publication="arXiv Working Paper",
                year=year,
                url_or_doi=link,
                abstract_or_excerpt=summary[:2200],
                citation_label=f"{first_author}{year_part} · arXiv",
            )
        )
    return docs


def fetch_rss_articles(limit: int = 8, timeout: float = 12.0) -> list[SourceDocument]:
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(DEFAULT_RSS_URL)
        resp.raise_for_status()
    parsed = feedparser.parse(resp.text)
    feed_title = parsed.feed.get("title") or "Research & Business Feed"
    docs: list[SourceDocument] = []
    for entry in parsed.entries[:limit]:
        title = html.unescape((entry.get("title") or "").strip())
        raw_sum = entry.get("summary") or entry.get("description") or ""
        summary = " ".join(re.sub(r"<[^>]+>", " ", html.unescape(raw_sum)).split())
        link = (entry.get("link") or "").strip()
        if not title or not summary:
            continue
        short_id = hashlib.sha1((link or title).encode("utf-8")).hexdigest()[:10]
        docs.append(
            SourceDocument(
                source_id=f"rss-{short_id}",
                source_type=SourceType.JOURNAL_ARTICLE,
                pillar=ContentPillar.BRAND_SECRETS,
                title=title,
                publication=feed_title,
                url_or_doi=link,
                abstract_or_excerpt=summary[:2000],
                citation_label=feed_title,
            )
        )
    return docs
