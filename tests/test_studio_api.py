"""Integration tests for the FastAPI local Design Studio endpoints."""

from pathlib import Path

from fastapi.testclient import TestClient

from content_engine.config import Settings
from content_engine.llm.client import MockProvider
from content_engine.studio.app import create_app


def test_studio_full_generate_edit_preview_export_flow(tmp_path: Path) -> None:
    settings = Settings(base_dir=tmp_path, llm_provider="mock")
    app = create_app(settings=settings, llm_override=MockProvider())
    client = TestClient(app)

    home = client.get("/")
    assert home.status_code == 200
    assert "CurionCore" in home.text

    disc = client.get("/api/sources/discover?provider=curated")
    assert disc.status_code == 200
    sources = disc.json()["sources"]
    assert len(sources) >= 1

    gen = client.post(
        "/api/projects/generate",
        json={
            "experience_input": {
                "title": "Why Leaving Cards at Home Cut My Dining Spend",
                "story_text": "Spending dropped from $600 to $320 when I switched to cash.",
                "source_context": "90-Day Field Note",
            },
            "theme": "journal_cream",
            "monetization_goal": "dm_lead_magnet",
        },
    )
    assert gen.status_code == 200
    project = gen.json()
    project_id = project["project_id"]

    # Edit Slide 1 headline and save back via PUT
    project["deck"]["slides"][0]["headline"] = "Cash Friction Cut Impulse Spend"
    upd = client.put(f"/api/projects/{project_id}", json=project)
    assert upd.status_code == 200
    assert upd.json()["deck"]["slides"][0]["headline"] == "Cash Friction Cut Impulse Spend"

    # Live slide HTML preview
    prev = client.post(
        f"/api/projects/{project_id}/preview-slide",
        json={
            "slide": upd.json()["deck"]["slides"][0],
            "total_slides": len(upd.json()["deck"]["slides"]),
            "theme": "journal_cream",
            "brand_handle": "@the.evidence.ledger",
            "fallback_citation": "90-Day Field Note",
        },
    )
    assert prev.status_code == 200
    assert "Cash Friction Cut Impulse Spend" in prev.text
    assert project["source"]["title"] in prev.text

    # Export PNG slides via Playwright
    exp = client.post(f"/api/projects/{project_id}/export", json={"include_reel": False})
    assert exp.status_code == 200
    exp_data = exp.json()
    assert len(exp_data["slide_urls"]) == len(project["deck"]["slides"])
    assert client.get(exp_data["preview_url"]).status_code == 200
