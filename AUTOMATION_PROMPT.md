# Trackathon Daily Sync Runbook (`/automation`)

Target runtime: Lightweight scheduled agent (`Flash` / `Helium` / `Neon` at `Low` thinking).
Constraint: Zero external LLM/DB APIs. All state lives in `data/hackathons.json`.

---

## Execution Steps

1. **Collect raw candidates**
   ```bash
   python scripts/fetch_raw.py --limit 25
   ```
   Check `.tmp/fetch_report.json` only if the command fails; partial source failures are expected and non-fatal.

2. **Load current state & candidates**
   - Read `data/hackathons.json` (existing records).
   - Read `.tmp/raw_candidates.json` (freshly scraped items + open `hackathon-submission` GitHub Issues).

3. **Archive expired events**
   - For every existing record in `data/hackathons.json` where `registration_deadline < today (YYYY-MM-DD)`, set `"archived": true`.
   - Do NOT delete archived records unless they are corrupted duplicates.

4. **Filter, deduplicate, and merge**
   - Keep ONLY genuine software/hardware engineering buildathons.
   - **Hard Drop Rules (zero exceptions):**
     - Drop any MCQ quiz, webinar, paid workshop, business case study, HR challenge, aptitude test, or trading competition.
     - Drop any candidate missing an explicit upcoming `registration_deadline` OR a direct `https://` `registration_url`.
     - **Never fabricate dates, prize pools, team sizes, or URLs.** Set `prize_pool_inr: null` if not explicitly stated.
     - Drop paid events (`entry_fee_inr > 0`) unless clearly an official flagship campus hackathon (`is_campus_circuit: true` AND `is_official_flagship_campus: true`).
   - **Deduplication:**
     - Generate deterministic `id`: lowercase kebab-case `organizer-title-year` (e.g. `cusat-make-a-ton-2027`).
     - Match against existing records by normalized `registration_url` (ignoring `utm_*` and trailing slashes) OR fuzzy title + year match. Update `last_verified_at` (ISO 8601 UTC) if already present.

5. **Validate strictly**
   ```bash
   python scripts/validate.py
   ```
   If exit code is non-zero, fix or drop the offending record(s) in `data/hackathons.json` and re-run until exit code is `0`.

6. **Commit and push if changed**
   ```bash
   git status --porcelain data/hackathons.json
   ```
   If output is non-empty:
   ```bash
   git add data/hackathons.json
   git commit -m "chore(data): daily hackathon sync [$(date +%Y-%m-%d)]"
   git push
   ```
   If no changes, exit cleanly without committing.
