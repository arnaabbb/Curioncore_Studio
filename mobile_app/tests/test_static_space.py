"""End-to-end mobile browser test for the zero-server static_space PWA."""

from __future__ import annotations

import functools
import http.server
import io
import socketserver
import threading
import zipfile
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

STATIC_DIR = Path(__file__).resolve().parent.parent / "static_space"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def test_static_space_generates_edits_and_exports_1080x1350_zip(tmp_path: Path) -> None:
    handler = functools.partial(_QuietHandler, directory=str(STATIC_DIR))
    with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()

        errors: list[str] = []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(
                viewport={"width": 390, "height": 844},
                accept_downloads=True,
            )
            page = context.new_page()
            page.on("pageerror", lambda err: errors.append(str(err)))

            page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load")
            assert "CurionCore" in page.title()
            manifest_txt = (STATIC_DIR / "manifest.webmanifest").read_text(encoding="utf-8")
            sw_txt = (STATIC_DIR / "sw.js").read_text(encoding="utf-8")
            assert '"start_url": "./index.html"' in manifest_txt
            assert 'fetch("./index.html")' in sw_txt

            # Verify linked paper URL is shown before and after export
            selected_href = page.get_attribute("#selectedPaperLink", "href")
            assert selected_href and "doi.org" in selected_href

            # Generate 6-slide post in offline demo mode
            page.click("#genBtn")
            page.wait_for_selector("#tab-edit.active")
            assert page.locator("#slideChips .chip").count() == 6
            assert len(page.input_value("#edPaperTitle")) > 10

            # Export 6 PNG slides + pure-JS ZIP
            page.click("#tab-edit button.primary")
            page.wait_for_selector("#tab-export.active")
            page.wait_for_function("document.querySelectorAll('#exportStrip .export-slide img').length === 6")
            export_href = page.get_attribute("#exportPaperLink", "href")
            assert export_href == selected_href

            with page.expect_download() as dl_info:
                page.click("#zipBtn")
            zip_path = tmp_path / "out.zip"
            dl_info.value.save_as(str(zip_path))

            with zipfile.ZipFile(zip_path) as zf:
                names = zf.namelist()
                assert "slides/slide_01.png" in names
                assert "slides/slide_06.png" in names
                assert "caption.txt" in names
                with Image.open(io.BytesIO(zf.read("slides/slide_01.png"))) as img1:
                    assert img1.size == (1080, 1350)
                with Image.open(io.BytesIO(zf.read("slides/slide_05.png"))) as img5:
                    assert img5.size == (1080, 1350)

            assert not errors, f"Unexpected JS errors: {errors}"
            browser.close()
        httpd.shutdown()
