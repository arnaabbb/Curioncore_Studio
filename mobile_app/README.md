# CurionCore Mobile PWA (`mobile_app/`)

A standalone, mobile-first Android Progressive Web App (PWA) for generating, editing, and downloading 6-slide research Instagram carousels from your phone—kept completely separate from your PC desktop project.

## Option A: Use Immediately on Android Over Wi-Fi (\$0)

1. Make sure your PC and Android phone are on the **same Wi-Fi**.
2. From `c:\Users\arnab\Documents\ContenCreation`, run:
   ```powershell
   .\mobile_app\start_mobile_wifi.ps1
   ```
3. It prints your local URL (for example `http://192.168.1.25:8010`).
4. Open that URL in **Chrome on Android**, tap **Install** (or Chrome menu `⋮` → **Add to Home screen**) to install **CurionCore** like a mobile app.
   *(If Windows Firewall prompts on first run, allow Private networks for Python.)*
5. Generate your 6-slide post and tap **Download All Slides (.zip)** (or **Save Slide 01..06**) to save PNGs directly onto your phone for Instagram!

## Option B: Deploy Free to the Cloud (\$0, Works Anywhere With PC Off)

`mobile_app/` includes a self-contained [Dockerfile](Dockerfile) and [pyproject.toml](pyproject.toml) using Microsoft's official Playwright Python image:
* **Hugging Face Spaces (Docker, Free):** Upload the `mobile_app/` folder as a new Docker Space (port `7860`), add `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` as Space Secrets (or enter your key inside the app's `⚙` Settings dialog on your phone!).
* **Render / Railway:** Point to `mobile_app/` as root directory using Docker deploy.
