"""Free OpenAlex API client for peer-reviewed papers and citation metadata."""

from __future__ import annotations

import hashlib
import httpx

from content_engine.models import ContentPillar, SourceDocument, SourceType

OPENALEX_WORKS_URL = "https://api.openalex.org/works"

# High-signal curated fallback studies used offline or when APIs are unreachable.
CURATED_STUDIES: list[SourceDocument] = [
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
            "MIT Sloan researchers Drazen Prelec and Duncan Simester ran sealed-bid auctions for "
            "sold-out Boston Celtics tickets and restaurant gift certificates. Half of the MBA "
            "participants were required to pay in cash within 24 hours; the other half paid by "
            "credit card. Even when liquidity was identical, credit-card bidders offered up to "
            "100% more than cash bidders (for example, $60.64 vs $28.51 in ticket auctions). "
            "The mechanism is 'coupling': physical cash triggers immediate pain of paying at the "
            "moment of purchase, whereas cards delay payment and mute emotional friction, causing "
            "chronic overspending on discretionary purchases."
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
            "In classic choice experiments by Huber, Payne, and Puto, consumers choosing between "
            "a budget option and a higher-priced premium option split roughly evenly. When researchers "
            "introduced a third 'asymmetrically dominated' decoy—priced nearly as high as the premium "
            "tier but clearly worse in quality—buyers pivoted sharply toward the premium target, lifting "
            "high-margin selection by 20% to 40%. Subscription platforms, movie theater popcorn sizes, "
            "and SaaS pricing tables rely on this exact middle-tier decoy to make their highest-margin "
            "plan look like an obvious bargain."
        ),
        citation_label="Huber, Payne & Puto (1982) · Journal of Consumer Research",
    ),
    SourceDocument(
        source_id="curated-mental-accounting",
        source_type=SourceType.RESEARCH_PAPER,
        pillar=ContentPillar.COGNITIVE_PSYCHOLOGY,
        title="Mental Accounting: Why Humans Treat Identical Dollars Differently Based on Labels",
        authors=["Richard H. Thaler"],
        publication="Journal of Behavioral Decision Making",
        year=1999,
        url_or_doi="https://doi.org/10.1002/(SICI)1099-0771(199909)12:3<183::AID-BDM318>3.0.CO;2-F",
        abstract_or_excerpt=(
            "Nobel laureate Richard Thaler demonstrated that even though every dollar has identical "
            "purchasing power, people sort money into rigid mental buckets: regular paycheck, bonus "
            "windfall, savings, and 'house money'. In experiments and household studies, consumers "
            "spend tax refunds and windfalls several times faster than earned wages—while simultaneously "
            "keeping emergency savings at 2% interest alongside 20% APR credit-card debt. Reframing "
            "all inflows into one unified net-worth pool removes this irrational wealth leak."
        ),
        citation_label="Thaler (1999) · J. Behavioral Decision Making",
    ),
    SourceDocument(
        source_id="curated-loss-aversion",
        source_type=SourceType.RESEARCH_PAPER,
        pillar=ContentPillar.COGNITIVE_PSYCHOLOGY,
        title="Prospect Theory: Why Losing $100 Hurts Roughly Twice as Much as Gaining $100 Feels Good",
        authors=["Daniel Kahneman", "Amos Tversky"],
        publication="Econometrica",
        year=1979,
        url_or_doi="https://doi.org/10.2307/1914185",
        abstract_or_excerpt=(
            "Kahneman and Tversky's landmark prospect theory experiments showed that human decisions "
            "are driven by changes from a reference point rather than total wealth. Most participants "
            "rejected a fair 50/50 coin flip unless the potential gain was roughly 2x the potential "
            "loss. This asymmetric loss aversion explains why investors panic-sell during minor dips, "
            "hold losing positions too long to avoid locking in a loss, and overpay for warranties "
            "and subscription protection plans."
        ),
        citation_label="Kahneman & Tversky (1979) · Econometrica",
    ),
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
            "signal pleasure—it encodes reward prediction error. Before learning, dopamine fires when "
            "an unexpected reward arrives. Once a cue predicts the reward, dopamine shifts forward to "
            "the cue itself, while an expected reward produces zero extra spike and a missing reward "
            "drops dopamine below baseline. This neural mechanism drives variable-ratio scrolling, "
            "gambling loops, and craving."
        ),
        citation_label="Schultz, Dayan & Montague (1997) · Science",
    ),
    SourceDocument(
        source_id="curated-choice-overload",
        source_type=SourceType.RESEARCH_PAPER,
        pillar=ContentPillar.BRAND_SECRETS,
        title="When Choice is Demotivating: Can One Desire Too Much of a Good Thing?",
        authors=["Sheena S. Iyengar", "Mark R. Lepper"],
        publication="Journal of Personality and Social Psychology",
        year=2000,
        url_or_doi="https://doi.org/10.1037/0022-3514.79.6.995",
        abstract_or_excerpt=(
            "In a famous grocery-store field experiment, researchers set up a tasting booth displaying "
            "either 24 gourmet jams or 6 jams. Although the 24-jam display attracted more initial "
            "browsers (60% vs 40%), only 3% of visitors bought a jar—compared to 30% of visitors at "
            "the 6-jam display, a 10x conversion lift. Too many options induce decision paralysis and "
            "buyer regret."
        ),
        citation_label="Iyengar & Lepper (2000) · J. Personality & Social Psychology",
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
            "Diary and cognitive-psychology studies show that roughly 43% of everyday behaviors are "
            "repeated in the same physical context almost daily without conscious goal deliberation. "
            "Once context-response associations form in procedural memory (basal ganglia), willpower "
            "alone rarely overrides cues. Changing the surrounding environment cue—not relying on "
            "motivation—is what breaks or rewires stubborn behavior patterns."
        ),
        citation_label="Wood & Neal (2007) · Psychological Review",
    ),
]


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """Rebuild readable abstract text from OpenAlex's abstract_inverted_index."""
    if not inverted_index:
        return ""
    positioned: list[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        for pos in positions:
            positioned.append((pos, word))
    positioned.sort(key=lambda item: item[0])
    return " ".join(word for _, word in positioned).strip()


def _infer_pillar(query: str, title: str) -> ContentPillar:
    text = f"{query} {title}".lower()
    if any(k in text for k in ("brand", "pricing", "marketing", "strategy", "retail", "firm")):
        return ContentPillar.BRAND_SECRETS
    if any(
        k in text
        for k in (
            "bias",
            "psychology",
            "cognitive",
            "neuroscience",
            "brain",
            "dopamine",
            "habit",
            "behavior",
            "decision",
            "perception",
        )
    ):
        return ContentPillar.COGNITIVE_PSYCHOLOGY
    return ContentPillar.MONEY_MATH


def search_openalex(
    query: str,
    *,
    limit: int = 10,
    page: int = 1,
    sort_by: str = "relevance_score:desc",
    min_year: int | None = None,
    email: str = "",
    pillar: ContentPillar | None = None,
    timeout: float = 12.0,
) -> list[SourceDocument]:
    """Query OpenAlex works with pagination and sorting and return SourceDocuments."""
    allowed_sorts = {
        "relevance_score:desc",
        "cited_by_count:desc",
        "publication_year:desc",
    }
    filters = ["has_abstract:true", "language:en", "type:article|preprint|book-chapter"]
    if min_year is not None:
        filters.append(f"publication_year:>{min_year - 1}")
    params: dict[str, str | int] = {
        "search": query,
        "filter": ",".join(filters),
        "sort": sort_by if sort_by in allowed_sorts else "relevance_score:desc",
        "page": max(1, page),
        "per-page": limit,
    }
    if email:
        params["mailto"] = email

    with httpx.Client(timeout=timeout) as client:
        response = client.get(OPENALEX_WORKS_URL, params=params)
        response.raise_for_status()
        payload = response.json()

    results: list[SourceDocument] = []
    for work in payload.get("results", []):
        abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
        if not abstract:
            continue

        title = (work.get("display_name") or work.get("title") or "Untitled Study").strip()
        year = work.get("publication_year")
        authors = [
            authorship.get("author", {}).get("display_name", "")
            for authorship in work.get("authorships", [])[:3]
            if authorship.get("author", {}).get("display_name")
        ]
        primary_loc = work.get("primary_location") or {}
        source_info = primary_loc.get("source") or {}
        publication = source_info.get("display_name") or "Peer-Reviewed Journal"
        doi_or_url = work.get("doi") or work.get("id") or ""
        short_id = hashlib.sha1((doi_or_url or title).encode("utf-8")).hexdigest()[:10]
        first_author = authors[0].split()[-1] if authors else publication
        year_str = f" ({year})" if year else ""
        citation_label = f"{first_author}{year_str} · {publication}"

        cited_by = work.get("cited_by_count")
        enriched_abstract = abstract[:2800]
        if isinstance(cited_by, int) and cited_by > 0:
            enriched_abstract = f"{enriched_abstract} (Cited by {cited_by:,} academic works.)"

        results.append(
            SourceDocument(
                source_id=f"oa-{short_id}",
                source_type=SourceType.RESEARCH_PAPER,
                pillar=pillar or _infer_pillar(query, title),
                title=title,
                authors=authors,
                publication=publication,
                year=year,
                url_or_doi=doi_or_url,
                abstract_or_excerpt=enriched_abstract,
                citation_label=citation_label,
            )
        )
    return results
