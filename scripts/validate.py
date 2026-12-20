from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import ValidationError

from schema import HackathonRecord

DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "hackathons.json"
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "ref"}


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    clean_query = [
        (k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=False) if k.lower() not in TRACKING_PARAMS
    ]
    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path.rstrip("/"),
            "",
            urlencode(sorted(clean_query)),
            "",
        )
    )


def validate_file(data_path: Path) -> int:
    if not data_path.exists():
        print(f"FAIL: Data file not found at {data_path}", file=sys.stderr)
        return 1

    try:
        raw = json.loads(data_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL: Invalid JSON in {data_path}: {exc}", file=sys.stderr)
        return 1

    if not isinstance(raw, list):
        print(f"FAIL: {data_path} must contain a top-level JSON array", file=sys.stderr)
        return 1

    errors: list[str] = []
    seen_ids: dict[str, int] = {}
    seen_urls: dict[str, str] = {}
    active_count = 0
    archived_count = 0

    for idx, entry in enumerate(raw):
        try:
            record = HackathonRecord.model_validate(entry)
        except ValidationError as exc:
            label = entry.get("id", f"index[{idx}]") if isinstance(entry, dict) else f"index[{idx}]"
            for err in exc.errors():
                loc = ".".join(str(part) for part in err["loc"])
                errors.append(f"[{label}] {loc}: {err['msg']}")
            continue

        if record.id in seen_ids:
            errors.append(f"[{record.id}] Duplicate id (first seen at index {seen_ids[record.id]})")
        else:
            seen_ids[record.id] = idx

        norm_url = normalize_url(record.registration_url)
        if norm_url in seen_urls:
            errors.append(f"[{record.id}] Duplicate registration_url already used by '{seen_urls[norm_url]}'")
        else:
            seen_urls[norm_url] = record.id

        if record.archived:
            archived_count += 1
        else:
            active_count += 1

    if errors:
        print(f"VALIDATION FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for line in errors:
            print(f"  - {line}", file=sys.stderr)
        return 1

    print(
        f"OK: {len(raw)} record(s) validated in {data_path} "
        f"({active_count} active, {archived_count} archived)."
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate data/hackathons.json against strict schema & quality gates.")
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_DATA_PATH,
        help="Path to hackathons JSON file (default: data/hackathons.json)",
    )
    args = parser.parse_args()
    sys.exit(validate_file(args.file))


if __name__ == "__main__":
    main()
