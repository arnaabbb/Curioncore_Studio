# The Evidence Ledger — \$0 AI Research & Design Studio

A **\$0-budget local AI studio** that turns peer-reviewed studies (OpenAlex, arXiv, RSS) and your own real experiences into **WSJ / Academic Journal Cream** Instagram Carousels (`1080x1350`) and optional Narrated Reels (`1080x1920`).

## Quickstart

1. Install Python dependencies and Chromium:
   ```powershell
   pip install -e ".[dev]"
   python -m playwright install chromium
   ```
2. Copy `.env.example` to `.env` (leave `LLM_PROVIDER=mock` to test offline, or set `LLM_PROVIDER=gemini` with a free `GEMINI_API_KEY`).
3. Launch the browser Design Studio:
   ```powershell
   content-engine studio
   ```
   Then open `http://127.0.0.1:8000` to pick a study or paste a real experience, edit any slide live, and export ready-to-post PNGs.

## Quick Sample Export (No API Key Needed)

```powershell
content-engine render-sample
```

## Optional Narrated Reels (MP4)

Install free FFmpeg on Windows (`winget install Gyan.FFmpeg`) and click **Export + Reel MP4** in the Studio (or pass `--include-reel` in CLI).
