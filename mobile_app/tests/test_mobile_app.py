"""Automated tests for the standalone CurionCore Mobile PWA."""

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.config import MobileSettings
from app.llm import MockMobileLLM
from app.main import create_app


def test_mobile_pwa_shell_manifest_sw_and_zip_export(tmp_path: Path) -> None:
    settings = MobileSettings(base_dir=tmp_path, llm_provider="mock")
    app = create_app(settings=settings, llm_override=MockMobileLLM(), skip_icon_gen=False)
    client = TestClient(app)

    # 1. Mobile UI shell, PWA manifest, service worker, and generated CurionCore icons
    home = client.get("/")
    assert home.status_code == 200
    assert "CurionCore" in home.text
    assert "/manifest.webmanifest" in home.text

    manifest = client.get("/manifest.webmanifest")
    assert manifest.status_code == 200
    assert manifest.json()["display"] == "standalone"

    sw = client.get("/sw.js")
    assert sw.status_code == 200
    assert "curioncore-mobile-v1" in sw.text

    icon_res = client.get("/static/icon-192.png")
    assert icon_res.status_code == 200
    with Image.open(io.BytesIO(icon_res.content)) as icon_img:
        assert icon_img.size == (192, 192)

    # 2. Discover curated psychology/neuroscience/money papers
    disc = client.get("/api/sources/discover?provider=curated")
    assert disc.status_code == 200
    sources = disc.json()["sources"]
    assert len(sources) >= 4

    # 3. Generate 6-slide research deck
    gen = client.post(
        "/api/projects/generate",
        json={
            "source": sources[0],
            "theme": "journal_cream",
            "monetization_goal": "dm_lead_magnet",
        },
    )
    assert gen.status_code == 200
    proj = gen.json()
    project_id = proj["project_id"]
    assert len(proj["deck"]["slides"]) == 6
    assert proj["deck"]["slides"][0]["paper_title"] == sources[0]["title"]

    # 4. Edit Slide 1 and preview
    proj["deck"]["slides"][0]["headline"] = "Why Your Brain Craves Anticipation"
    upd = client.put(f"/api/projects/{project_id}", json=proj)
    assert upd.status_code == 200

    prev = client.post(
        f"/api/projects/{project_id}/preview-slide",
        json={
            "slide": upd.json()["deck"]["slides"][0],
            "total_slides": 6,
            "theme": "journal_cream",
            "brand_handle": "@curioncore",
            "fallback_citation": sources[0]["citation_label"],
        },
    )
    assert prev.status_code == 200
    assert "Why Your Brain Craves Anticipation" in prev.text

    # 5. Export PNGs and download ZIP bundle
    exp = client.post(f"/api/projects/{project_id}/export")
    assert exp.status_code == 200
    exp_data = exp.json()
    assert len(exp_data["slide_urls"]) == 6

    zip_res = client.get(exp_data["zip_url"])
    assert zip_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
        names = zf.namelist()
        assert "slides/slide_01.png" in names
        assert "slides/slide_06.png" in names
        assert "caption.txt" in names
        assert "source.json" in names
