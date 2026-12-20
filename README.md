# Trackathon

Zero-API, git-backed Indian Hackathon Tracker focused strictly on **high-signal engineering buildathons** — filtering out paid entry traps, MCQ quizzes, webinars, and HR/business case studies — with first-class coverage of national platforms and regional campus tech circuits (NITs, IIITs, IITs, IEEE/IEDC chapters, and South India / Kerala college fests).

## Architecture

- **Zero Paid APIs / Zero External DB:** All verified state lives in `data/hackathons.json`.
- **Deterministic Collection (`scripts/fetch_raw.py`):** Headless Chromium (`playwright`) + `httpx` + `BeautifulSoup` collector for Devfolio, Unstop (Coding), Hack2Skill, MLH, `sources/campus_feeds.json`, and crowdsourced GitHub Issues (`hackathon-submission`).
- **Strict Quality Gate (`scripts/schema.py` & `scripts/validate.py`):** Pydantic v2 validator enforcing deterministic `organizer-title-year` IDs, live HTTPS links, active deadlines, and automatic rejection of quizzes/webinars/paid traps.
- **Daily Sync (`AUTOMATION_PROMPT.md`):** Token-efficient runbook for a scheduled Antigravity `/automation` agent.
- **Static Frontend (`web/`):** Dark-mode Vite + React + TypeScript + Tailwind UI deployable free on GitHub Pages, Vercel, or Cloudflare Pages.

## Local Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium

# Test collector & validator
python scripts/fetch_raw.py --dry-run
python scripts/validate.py

# Run frontend
cd web && npm install && npm run dev
```
