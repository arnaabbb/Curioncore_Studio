"""Scholarly multi-source discovery across Psychology, Neuroscience, Cognition, and Economics."""

from __future__ import annotations

import hashlib
import html
import re

import httpx

from content_engine.models import ContentPillar, SourceDocument, SourceType
from content_engine.sources.openalex import search_openalex

SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
CROSSREF_WORKS_URL = "https://api.crossref.org/works"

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


def search_semantic_scholar(
    query: str,
    *,
    limit: int = 8,
    page: int = 1,
    pillar: ContentPillar = ContentPillar.COGNITIVE_PSYCHOLOGY,
    timeout: float = 10.0,
) -> list[SourceDocument]:
    """Query Semantic Scholar Graph API for papers with abstracts and citation counts."""
    offset = max(0, (page - 1) * limit)
    params = {
        "query": query,
        "offset": offset,
        "limit": limit,
        "fields": "title,abstract,year,venue,citationCount,authors,url,externalIds",
    }
    with httpx.Client(timeout=timeout) as client:
        response = client.get(SEMANTIC_SCHOLAR_URL, params=params)
        response.raise_for_status()
        payload = response.json()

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
        doi = f"https://doi.org/{ext['DOI']}" if ext.get("DOI") else ""
        url = doi or paper.get("url") or ""
        citations = paper.get("citationCount")
        excerpt = abstract[:2800]
        if isinstance(citations, int) and citations > 0:
            excerpt = f"{excerpt} (Cited by {citations:,} academic works.)"

        first_author = authors[0].split()[-1] if authors else publication
        year_part = f" ({year})" if year else ""
        short_id = hashlib.sha1((url or title).encode("utf-8")).hexdigest()[:10]
        docs.append(
            SourceDocument(
                source_id=f"s2-{short_id}",
                source_type=SourceType.RESEARCH_PAPER,
                pillar=pillar,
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


def resolve_domain_query(query: str, domain: str) -> tuple[str, ContentPillar | None]:
    """Combine user search text with an optional field preset."""
    cleaned = query.strip()
    if domain in DOMAIN_PRESETS:
        preset_query, preset_pillar = DOMAIN_PRESETS[domain]
        combined = cleaned if cleaned else preset_query
        return combined, preset_pillar
    return cleaned or "cognitive psychology decision making", None


def search_scholar_openalex(
    query: str,
    *,
    domain: str = "all",
    page: int = 1,
    sort_by: str = "relevance_score:desc",
    min_year: int | None = None,
    email: str = "",
    limit: int = 10,
) -> list[SourceDocument]:
    """Search OpenAlex across psychology, neuroscience, cognition, and economics."""
    resolved_query, pillar = resolve_domain_query(query, domain)
    return search_openalex(
        resolved_query,
        limit=limit,
        page=page,
        sort_by=sort_by,
        min_year=min_year,
        email=email,
        pillar=pillar,
    )


def _strip_jats(raw: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html.unescape(raw or "")).split())


def search_crossref(
    query: str,
    *,
    limit: int = 6,
    page: int = 1,
    pillar: ContentPillar = ContentPillar.COGNITIVE_PSYCHOLOGY,
    timeout: float = 10.0,
) -> list[SourceDocument]:
    """Fuzzy title & bibliographic search via Crossref API."""
    params = {
        "query.title": query,
        "rows": limit,
        "offset": max(0, (page - 1) * limit),
        "sort": "relevance",
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(CROSSREF_WORKS_URL, params=params)
        resp.raise_for_status()
        items = resp.json().get("message", {}).get("items", [])

    docs: list[SourceDocument] = []
    for item in items:
        titles = item.get("title") or []
        title = _strip_jats(titles[0]) if titles else ""
        if not title:
            continue
        abstract = _strip_jats(item.get("abstract") or "")
        authors = [
            f"{a.get('given', '')} {a.get('family', '')}".strip()
            for a in (item.get("author") or [])[:3]
            if a.get("family") or a.get("given")
        ]
        containers = item.get("container-title") or []
        publication = _strip_jats(containers[0]) if containers else "Peer-Reviewed Publication"
        date_parts = (
            (item.get("published-print") or item.get("published-online") or item.get("created") or {})
            .get("date-parts", [[None]])
        )
        year = date_parts[0][0] if date_parts and date_parts[0] else None
        doi = item.get("DOI") or ""
        url = f"https://doi.org/{doi}" if doi else (item.get("URL") or "")
        if not abstract:
            abstract = (
                f"Published study '{title}' in {publication}"
                f"{f' ({year})' if year else ''}. Open the DOI link to read full details."
            )
        first_author = authors[0].split()[-1] if authors else publication
        year_part = f" ({year})" if year else ""
        short_id = hashlib.sha1((url or title).encode("utf-8")).hexdigest()[:10]
        docs.append(
            SourceDocument(
                source_id=f"cr-{short_id}",
                source_type=SourceType.RESEARCH_PAPER,
                pillar=pillar,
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


def search_all_internet(
    query: str,
    *,
    domain: str = "all",
    page: int = 1,
    sort_by: str = "relevance_score:desc",
    email: str = "",
    limit: int = 10,
) -> list[SourceDocument]:
    """Combine Crossref fuzzy title search with OpenAlex results, deduplicated."""
    resolved_query, pillar = resolve_domain_query(query, domain)
    combined: list[SourceDocument] = []
    seen_titles: set[str] = set()

    if query.strip():
        try:
            cr_docs = search_crossref(
                resolved_query,
                limit=5,
                page=page,
                pillar=pillar or ContentPillar.COGNITIVE_PSYCHOLOGY,
            )
            for doc in cr_docs:
                key = doc.title.lower().strip()
                if key not in seen_titles:
                    seen_titles.add(key)
                    combined.append(doc)
        except Exception:
            pass

    try:
        oa_docs = search_openalex(
            resolved_query,
            limit=limit,
            page=page,
            sort_by=sort_by,
            email=email,
            pillar=pillar,
        )
        for doc in oa_docs:
            key = doc.title.lower().strip()
            if key not in seen_titles:
                seen_titles.add(key)
                combined.append(doc)
    except Exception:
        if not combined:
            raise

    return combined[:limit]
