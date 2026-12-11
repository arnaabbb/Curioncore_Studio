"""Free research paper, journal article, and real-experience connectors."""

from content_engine.sources.arxiv_rss import (
    build_experience_source,
    fetch_arxiv_papers,
    fetch_rss_articles,
)
from content_engine.sources.experiences import list_experience_notes
from content_engine.sources.openalex import CURATED_STUDIES, search_openalex

__all__ = [
    "CURATED_STUDIES",
    "build_experience_source",
    "fetch_arxiv_papers",
    "fetch_rss_articles",
    "list_experience_notes",
    "search_openalex",
]
