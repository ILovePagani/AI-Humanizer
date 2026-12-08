# Phase 4: Public Website

**Goal:** Free, open-source web app for humanizing text
**Depends on:** Phase 3 (core logic stable, config-driven)

## Architecture Options

### Option A: Static Site + Serverless Function
- Frontend: Vanilla JS / Alpine.js / htmx (no build step)
- Backend: Cloudflare Workers / Vercel Functions / Netlify Functions
- Python scripts compiled to WASM via Pyodide, or ported to JS
- Pros: Free tier generous, no server management, global CDN
- Cons: Python→JS port effort, cold starts

### Option B: Python Backend (FastAPI) + Simple Frontend
- Backend: FastAPI on Fly.io / Railway / Render (free tiers)
- Frontend: Jinja2 templates + htmx
- Pros: Native Python, easy to run scripts, websockets for streaming
- Cons: Server costs, more ops

### Option C: Client-Side Only (WASM)
- Port measure/audit/humanize to Pyodide
- Run entirely in browser
- Pros: Zero backend cost, privacy (text never leaves browser), free hosting
- Cons: Pyodide bundle ~20MB, slower first load

**Recommendation:** Start with **Option C (WASM)** for "free for everyone" promise. No server costs, maximum privacy, trivial deployment (GitHub Pages / Cloudflare Pages / Netlify).

## Technical Plan

### 1. Python → WASM Port
- [ ] Create `web/` directory
- [ ] `pyodide-lock.json` with dependencies (stdlib only — no third-party)
- [ ] Port `measure.py` → `measure_pyodide.py` (remove file I/O, use string I/O)
- [ ] Port `audit.py` → `audit_pyodide.py`
- [ ] Create `humanize_core.py` — pure function `humanize(text, options) -> result`
- [ ] Build: `pyodide build` → `web/dist/`

### 2. Frontend
- [ ] `web/index.html` — Single page
  - Textarea input (paste or type)
  - Genre/intensity/format selectors (from Phase 3)
  - "Humanize" button
  - Output area (copy button, download)
  - Metrics panel (measure.py results, audit flags)
  - Voice profile upload (optional, stored in localStorage)
- [ ] `web/app.js` — Load Pyodide, call `humanize_core`, render results
- [ ] `web/styles.css` — Clean, responsive, dark mode

### 3. Deployment
- [ ] GitHub Actions: build Pyodide → deploy to GitHub Pages
- [ ] Custom domain (optional): `humanizer.dev` or similar
- [ ] Analytics: privacy-friendly (Plausible / Umami / none)

### 4. Features
- [ ] Streaming output (show progress for long texts)
- [ ] Before/after diff view
- [ ] Batch mode (multiple paragraphs)
- [ ] API endpoint (optional, rate-limited): `POST /api/humanize`

## Success Criteria

- [ ] Loads in <3s on 3G
- [ ] Works offline (Service Worker cache)
- [ ] No text sent to server (verified)
- [ ] Passes same detector benchmarks as CLI
- [ ] Accessible (WCAG AA)
-   - [ ] Free hosting, zero ongoing cost