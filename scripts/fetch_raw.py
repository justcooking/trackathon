from __future__ import annotations

import argparse
import asyncio
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

ROOT_DIR = Path(__file__).resolve().parent.parent
TMP_DIR = ROOT_DIR / ".tmp"
CANDIDATES_PATH = TMP_DIR / "raw_candidates.json"
REPORT_PATH = TMP_DIR / "fetch_report.json"
CAMPUS_FEEDS_PATH = ROOT_DIR / "sources" / "campus_feeds.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

NATIONAL_SOURCES: list[dict[str, Any]] = [
    {
        "id": "devfolio-open",
        "name": "Devfolio Hackathons",
        "platform": "devfolio",
        "url": "https://devfolio.co/hackathons/open",
        "fetch_mode": "playwright",
        "link_filter": "/hackathons",
        "is_campus_circuit": False,
    },
    {
        "id": "unstop-hackathons",
        "name": "Unstop Coding & Software Hackathons",
        "platform": "unstop",
        "url": "https://unstop.com/hackathons?oppstatus=open&category=Coding",
        "fetch_mode": "playwright",
        "link_filter": "/hackathons/",
        "is_campus_circuit": False,
    },
    {
        "id": "hack2skill-open",
        "name": "Hack2Skill Hackathons",
        "platform": "hack2skill",
        "url": "https://hack2skill.com/#hackathons",
        "fetch_mode": "playwright",
        "link_filter": "hack",
        "is_campus_circuit": False,
    },
    {
        "id": "mlh-india-season",
        "name": "MLH Upcoming Hackathons",
        "platform": "other",
        "url": "https://mlh.io/seasons/2027/events",
        "fetch_mode": "httpx",
        "link_filter": "http",
        "is_campus_circuit": False,
    },
]

DATE_HINT_RE = re.compile(
    r"(?:\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4}\b|"
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}(?:[-–]\d{1,2})?,?\s+\d{4}\b|"
    r"\b202[6-9]-\d{2}-\d{2}\b)",
    re.IGNORECASE,
)
FEE_HINT_RE = re.compile(r"(?:free|₹\s?\d[\d,]*|inr\s?\d[\d,]*|rs\.?\s?\d[\d,]*)", re.IGNORECASE)


def clean_text(text: str, max_len: int = 420) -> str:
    collapsed = re.sub(r"\s+", " ", text).strip()
    return collapsed[:max_len]


def extract_candidates_from_html(
    html: str,
    base_url: str,
    source: dict[str, Any],
    limit: int,
) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    keywords = [k.lower() for k in source.get("keywords", [])]
    link_filter = source.get("link_filter", "")

    candidates: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue

        full_url = urljoin(base_url, href)
        if not full_url.startswith("https://") or full_url in seen_urls:
            continue

        card = anchor.find_parent(["article", "section", "li", "div"]) or anchor
        raw_text = clean_text(card.get_text(" ", strip=True))
        title_text = clean_text(anchor.get_text(" ", strip=True), max_len=140)
        combined = f"{title_text} {raw_text} {full_url}".lower()

        if link_filter and link_filter not in full_url.lower():
            if not keywords or not any(kw in combined for kw in keywords):
                continue

        if keywords and not any(kw in combined for kw in keywords):
            continue

        if len(raw_text) < 20:
            continue

        seen_urls.add(full_url)
        candidates.append(
            {
                "source_id": source["id"],
                "source_name": source["name"],
                "platform": source["platform"],
                "is_campus_circuit": bool(source.get("is_campus_circuit", False)),
                "state_hint": source.get("state"),
                "title_hint": title_text or raw_text[:100],
                "outbound_url": full_url,
                "date_hints": DATE_HINT_RE.findall(raw_text)[:4],
                "fee_hints": FEE_HINT_RE.findall(raw_text)[:4],
                "raw_text": raw_text,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        if len(candidates) >= limit:
            break

    return candidates


async def fetch_via_httpx(url: str, timeout_s: float = 15.0) -> tuple[str | None, int | None, str | None]:
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "en-IN,en;q=0.9"}
    try:
        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=timeout_s) as client:
            resp = await client.get(url)
            if resp.status_code in (403, 429, 503):
                return None, resp.status_code, f"Blocked or rate-limited (HTTP {resp.status_code})"
            if resp.status_code >= 400:
                return None, resp.status_code, f"HTTP {resp.status_code}"
            return resp.text, resp.status_code, None
    except httpx.TimeoutException:
        return None, None, "Timeout"
    except httpx.HTTPError as exc:
        return None, None, f"HTTP error: {exc}"


async def fetch_via_playwright(url: str, timeout_ms: int = 20000) -> tuple[str | None, int | None, str | None]:
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return None, None, "playwright not installed"

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(user_agent=USER_AGENT, locale="en-IN")
            page = await context.new_page()
            response = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            await page.wait_for_timeout(2500)
            status = response.status if response else None
            html = await page.content()
            await browser.close()

            if status in (403, 429, 503) or "just a moment" in html.lower()[:1500]:
                return None, status, f"Blocked by bot protection (HTTP {status})"
            return html, status, None
    except Exception as exc:
        return None, None, f"Playwright error: {exc}"


def fetch_github_issue_submissions(limit: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    started = time.monotonic()
    if not shutil.which("gh"):
        return [], {
            "source_id": "github-issues",
            "status": "skipped",
            "reason": "gh CLI not found in PATH",
            "count": 0,
            "duration_ms": int((time.monotonic() - started) * 1000),
        }

    cmd = [
        "gh",
        "issue",
        "list",
        "--label",
        "hackathon-submission",
        "--state",
        "open",
        "--limit",
        str(limit),
        "--json",
        "number,title,body,url,createdAt",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
        if proc.returncode != 0:
            return [], {
                "source_id": "github-issues",
                "status": "skipped",
                "reason": clean_text(proc.stderr or "gh CLI not authenticated", 180),
                "count": 0,
                "duration_ms": int((time.monotonic() - started) * 1000),
            }

        issues = json.loads(proc.stdout or "[]")
        candidates: list[dict[str, Any]] = []
        for issue in issues:
            body = issue.get("body") or ""
            urls = re.findall(r"https://[^\s)\]>\"']+", body)
            candidates.append(
                {
                    "source_id": "github-issues",
                    "source_name": "Crowdsourced GitHub Issue",
                    "platform": "campus",
                    "is_campus_circuit": True,
                    "state_hint": None,
                    "title_hint": issue.get("title", ""),
                    "outbound_url": urls[0] if urls else issue.get("url", ""),
                    "date_hints": DATE_HINT_RE.findall(body)[:4],
                    "fee_hints": FEE_HINT_RE.findall(body)[:4],
                    "raw_text": clean_text(f"Issue #{issue.get('number')}: {issue.get('title')} | {body}", 600),
                    "issue_number": issue.get("number"),
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        return candidates, {
            "source_id": "github-issues",
            "status": "ok",
            "count": len(candidates),
            "duration_ms": int((time.monotonic() - started) * 1000),
        }
    except Exception as exc:
        return [], {
            "source_id": "github-issues",
            "status": "error",
            "reason": str(exc),
            "count": 0,
            "duration_ms": int((time.monotonic() - started) * 1000),
        }


def load_campus_feeds() -> list[dict[str, Any]]:
    if not CAMPUS_FEEDS_PATH.exists():
        return []
    data = json.loads(CAMPUS_FEEDS_PATH.read_text(encoding="utf-8"))
    return data.get("feeds", [])


async def run_collector(limit_per_source: int, dry_run: bool, skip_playwright: bool) -> None:
    sources = [*NATIONAL_SOURCES, *load_campus_feeds()]
    all_candidates: list[dict[str, Any]] = []
    report_entries: list[dict[str, Any]] = []

    if dry_run:
        print(f"DRY RUN: {len(sources)} configured web sources + GitHub Issues")
        for src in sources:
            print(f"  - [{src['platform']}] {src['id']} ({src['fetch_mode']}): {src['url']}")
        return

    for idx, src in enumerate(sources):
        started = time.monotonic()
        mode = src.get("fetch_mode", "httpx")
        if mode == "playwright" and skip_playwright:
            mode = "httpx"

        if mode == "playwright":
            html, status_code, err = await fetch_via_playwright(src["url"])
            if err and "not installed" in err:
                html, status_code, err = await fetch_via_httpx(src["url"])
        else:
            html, status_code, err = await fetch_via_httpx(src["url"])

        if err or not html:
            report_entries.append(
                {
                    "source_id": src["id"],
                    "url": src["url"],
                    "status": "failed",
                    "http_status": status_code,
                    "reason": err or "Empty response",
                    "count": 0,
                    "duration_ms": int((time.monotonic() - started) * 1000),
                }
            )
        else:
            extracted = extract_candidates_from_html(html, src["url"], src, limit=limit_per_source)
            all_candidates.extend(extracted)
            report_entries.append(
                {
                    "source_id": src["id"],
                    "url": src["url"],
                    "status": "ok",
                    "http_status": status_code,
                    "count": len(extracted),
                    "duration_ms": int((time.monotonic() - started) * 1000),
                }
            )

        if idx < len(sources) - 1:
            await asyncio.sleep(1.2)

    issue_candidates, issue_report = fetch_github_issue_submissions(limit=limit_per_source)
    all_candidates.extend(issue_candidates)
    report_entries.append(issue_report)

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    CANDIDATES_PATH.write_text(json.dumps(all_candidates, indent=2, ensure_ascii=False), encoding="utf-8")

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_candidates": len(all_candidates),
        "sources_ok": sum(1 for r in report_entries if r["status"] == "ok"),
        "sources_failed": sum(1 for r in report_entries if r["status"] == "failed"),
        "sources": report_entries,
    }
    REPORT_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"Collected {len(all_candidates)} raw candidate(s) across {len(report_entries)} source(s) "
        f"({summary['sources_ok']} ok, {summary['sources_failed']} failed)."
    )
    print(f"Wrote {CANDIDATES_PATH} and {REPORT_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Deterministic raw collector for Indian engineering buildathons.")
    parser.add_argument("--limit", type=int, default=20, help="Max candidates to extract per source (default: 20)")
    parser.add_argument("--dry-run", action="store_true", help="List configured sources without making network calls")
    parser.add_argument(
        "--no-playwright",
        action="store_true",
        help="Force httpx-only mode even for JS-rendered sources",
    )
    args = parser.parse_args()
    asyncio.run(run_collector(limit_per_source=args.limit, dry_run=args.dry_run, skip_playwright=args.no_playwright))


if __name__ == "__main__":
    main()
