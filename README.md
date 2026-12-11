# CurionCore Studio — \$0 Research-Backed Instagram Carousel & Reel Engine

**CurionCore** (`@curioncore`) is a **\$0-budget AI Research & Visual Design Studio** that turns peer-reviewed research papers, academic journals, documented brand case studies, and real-world experiences into publication-grade **6-slide Instagram Carousels (`1080×1350`)** and optional **Narrated Reels (`1080×1920`)**.

It includes **both**:
1. **Desktop Studio & CLI (`src/content_engine/`)** — Local Python + FastAPI + Playwright Chromium studio with live slide editing, SVG charts, and MP4 Reel export.
2. **Independent Mobile PWA (`mobile_app/static_space/`)** — A zero-server HTML5 Canvas Progressive Web App you can host free on **Hugging Face Static Spaces** (or GitHub Pages) and install directly on Android to generate & download `.zip` slide bundles with your PC turned off.

---

## Core Features

### 1. The 6-Slide Research Paper Format
Every generated carousel follows a high-retention editorial flow grounded in a real `SourceDocument`:
1. **`01 · THE HOOK`** — Curiosity-gap headline + **smaller original paper title** underneath + authors, publication & year.
2. **`02 · THE PROBLEM`** — What gap researchers wanted to solve, why it mattered, and prior limitations.
3. **`03 · THE CORE IDEA`** — The central mechanism or innovation explained clearly in plain English.
4. **`04 · HOW THEY DID IT`** — Study design, methodology, sample/dataset, and evaluation metrics.
5. **`05 · THE RESULTS (EVIDENCE)`** — Key findings, baseline comparisons, and an inline bar chart.
6. **`06 · WHY IT MATTERS`** — Real-world applications, limitations, CTA, and clickable/linked paper DOI or URL.

### 2. Multi-Source Research & Experience Discovery (\$0)
* **All Internet Papers (`scholar_all`):** Combines **Crossref** fuzzy title matching (handles slight typos in paper names) with **OpenAlex** (250M+ works, inverted-index abstract reconstruction).
* **Latest Papers (`2024–2026`):** Filters OpenAlex (`publication_year:>2023`) across **Psychology & Biases**, **Neuroscience & Habits**, **Behavior Patterns**, **Money Math & Finance**, and **Brand & Pricing**.
* **Additional PC Connectors:** **Semantic Scholar**, **arXiv** (`q-bio.NC`, `q-fin`, `econ`), **Business RSS** (*The Conversation*), and authentic local Markdown notes in [`data/experiences/`](data/experiences/README.md).
* **Google Scholar Shortcut:** Built-in dynamic `Google Scholar ↗` search bar + one-click paste form for importing any paper or real experience.

### 3. Editorial Design System & Logo Seal
* **3 Built-in Themes:**
  * `journal_cream` — **WSJ / Academic Journal Cream** (`#F6F3EC` warm grid, `#141413` ink black, `#9A3412` rust-terracotta accents)
  * `dark_noir` — **Dark Financial Noir** (`#0B0E11` slate, `#10B981` emerald)
  * `swiss_contrast` — **Modern Swiss High-Contrast** (`#FFFFFF` / `#09090B` / `#1D4ED8`)
* **Old-Money Research Seal (`assets/curioncore_logo.png`):** Circular `1080×1080` CurionCore `CC` crest embedded in slide headers and regenerable via CLI (`warm_emerald` or `warm_oxblood`).
* **Smart Inline Charts:** Plots positive and negative values cleanly around a zero baseline.

### 4. \$0 Pluggable AI & Citation Guardrails
* **Providers:** **Gemini API Free Tier** (`gemini-3-flash-preview` with automatic fallback across `gemini-3.1-flash-lite-preview`, `gemini-flash-latest`, and `gemini-3.1-flash-lite`), **Groq**, **Ollama** (local), and **Mock** (offline deterministic demos).
* **Reviewer Guardrails:** Validates slide counts, mobile word budgets, mandatory source citations, and educational non-financial-advice disclaimers on `money_math` posts.

---

## Project Structure

```text
ContenCreation/
├── assets/
│   └── curioncore_logo.png        # 1080x1080 CurionCore Old-Money Research Seal
├── data/
│   └── experiences/               # Drop Markdown real-experience notes here
├── mobile_app/
│   ├── app/                       # Standalone FastAPI + Playwright mobile PWA server
│   ├── static_space/              # Zero-server HTML5 Canvas PWA (for HF Static Spaces / GitHub Pages)
│   ├── tests/                     # Mobile PWA & static_space Playwright browser tests
│   ├── Dockerfile                 # Container spec for mobile_app server
│   └── start_mobile_wifi.ps1      # Launch mobile server on local Wi-Fi (port 8010)
├── src/content_engine/
│   ├── agents/                    # WriterAgent (6-slide + Reel) & ReviewAgent
│   ├── llm/                       # Gemini, Groq, Ollama & Mock JSON providers
│   ├── renderer/                  # Jinja2 templates, SVG charts, Playwright PNG/MP4 & logo generator
│   ├── sources/                   # OpenAlex, Crossref, Semantic Scholar, arXiv, RSS & experiences
│   ├── studio/                    # FastAPI backend & 3-column browser Design Studio UI
│   ├── cli.py                     # Typer CLI commands
│   ├── config.py                  # Pydantic Settings (.env loader)
│   └── models.py                  # Shared Pydantic data contracts
├── tests/                         # Unit & integration test suite
├── .env.example                   # Safe environment template (never commit .env!)
└── pyproject.toml                 # Dependencies and content-engine CLI entrypoint
```

---

## Desktop Quickstart (Windows / Python 3.11+)

### 1. Install Dependencies & Playwright Chromium
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\python -m playwright install chromium
```

### 2. Configure Environment (`.env`)
Copy `.env.example` to `.env` and add your free key from [Google AI Studio](https://aistudio.google.com):
```env
BRAND_HANDLE=@curioncore
BRAND_NAME=CurionCore
THEME=journal_cream

LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3-flash-preview
```
*(Leave `LLM_PROVIDER=mock` if you want to test layouts offline without an API key.)*

### 3. Launch the Design Studio
```powershell
.\.venv\Scripts\content-engine studio --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000`** in your browser to search papers, generate 6-slide drafts, edit slides live, preview `1080×1350` cards, and export PNGs + `caption.txt` into `output/exports/`.

### Other Useful CLI Commands
```powershell
# Export an offline sample 6-slide carousel immediately
.\.venv\Scripts\content-engine render-sample

# Fetch a paper or Markdown experience and export directly from CLI
.\.venv\Scripts\content-engine generate --topic "dopamine habit formation"
.\.venv\Scripts\content-engine generate --experience-file data/experiences/sample_experience.md

# Regenerate the 1080x1080 CurionCore profile seal (warm_emerald or warm_oxblood)
.\.venv\Scripts\content-engine render-logo --variant warm_emerald --output assets/curioncore_logo.png
```
*(Optional: Install FFmpeg via `winget install Gyan.FFmpeg` to assemble narrated `reel.mp4` videos using `edge-tts` + `ffmpeg` when passing `--include-reel` or clicking **Export + Reel MP4**.)*

---

## Independent Mobile PWA (Android / No PC Required)

Inside [`mobile_app/static_space/`](mobile_app/static_space/README.md) is a **100% static browser app** (`index.html`, `manifest.webmanifest`, `sw.js`, `icon-192.png`, `icon-512.png`):

1. Upload those files to a **Free Hugging Face Static Space** (`Static → Blank → Public`) or GitHub Pages.
2. Open the `https://` URL in **Chrome on Android** and tap **Install** to add **CurionCore** to your home screen.
3. Tap **⚙** inside the app once to save your Gemini API key privately in your phone's `localStorage` (nothing is stored on the server).
4. Search OpenAlex/Crossref, generate 6-slide carousels, export `1080×1350` PNGs or a `.zip` bundle via HTML5 Canvas, and post straight to Instagram.

*(Alternatively, run `.\mobile_app\start_mobile_wifi.ps1` to use the Playwright-powered mobile server over home Wi-Fi on port `8010`.)*

---

## Running Automated Tests

```powershell
# Desktop Studio & pipeline tests (13 tests)
.\.venv\Scripts\pytest -v tests

# Mobile PWA & static_space Playwright tests (2 tests)
$env:PYTHONPATH="mobile_app"
.\.venv\Scripts\python -m pytest -v mobile_app\tests
```

---

## Security & Git Hygiene
* **Never commit `.env`** (contains your `GEMINI_API_KEY`). Both `.gitignore` and `mobile_app/.gitignore` exclude `.env`, `.venv/`, `output/`, `data/drafts/`, and cache folders automatically.
* All financial/behavioral posts are strictly educational and include source citations (`Author/Journal, Year` + DOI/URL).
