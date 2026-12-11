"""Load authentic real-experience notes from data/experiences/*.md."""

from __future__ import annotations

from pathlib import Path

from content_engine.models import ContentPillar, SourceDocument
from content_engine.sources.arxiv_rss import build_experience_source


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, raw.strip()

    meta: dict[str, str] = {}
    end_idx = -1
    for idx in range(1, len(lines)):
        line = lines[idx].strip()
        if line == "---":
            end_idx = idx
            break
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip().lower()] = value.strip()

    body = "\n".join(lines[end_idx + 1 :]).strip() if end_idx != -1 else raw.strip()
    return meta, body


def list_experience_notes(experiences_dir: Path) -> list[SourceDocument]:
    """Read Markdown experience notes (excluding README.md) as SourceDocuments."""
    if not experiences_dir.exists():
        return []

    docs: list[SourceDocument] = []
    for md_file in sorted(experiences_dir.glob("*.md")):
        if md_file.name.lower() == "readme.md":
            continue
        raw = md_file.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        if not body:
            continue

        pillar_raw = meta.get("pillar", "real_experiences")
        try:
            pillar = ContentPillar(pillar_raw)
        except ValueError:
            pillar = ContentPillar.REAL_EXPERIENCES

        docs.append(
            build_experience_source(
                title=meta.get("title") or md_file.stem.replace("_", " ").title(),
                story_text=body,
                pillar=pillar,
                source_context=meta.get("context") or "Real Experience Note",
                reference_url=meta.get("url") or "",
            )
        )
    return docs
