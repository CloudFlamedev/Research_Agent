"""Helpers for source normalization, date checks, and citation checks."""

from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import (
    parse_qsl,
    urlencode,
    urlsplit,
    urlunsplit,
)

from bs4 import BeautifulSoup


TRACKING_PARAMS = {
    "fbclid",
    "gclid",
    "dclid",
    "msclkid",
    "mc_cid",
    "mc_eid",
}

MONTH_PATTERN = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)

DATE_PATTERNS = [
    re.compile(rf"\b(?:{MONTH_PATTERN})\.?\s+\d{{1,2}},?\s+20\d{{2}}\b", re.I),
    re.compile(rf"\b\d{{1,2}}\s+(?:{MONTH_PATTERN})\.?\s+20\d{{2}}\b", re.I),
    re.compile(r"\b20\d{2}-\d{2}-\d{2}\b"),
    re.compile(rf"\b(?:{MONTH_PATTERN})\.?\s+20\d{{2}}\b", re.I),
]


def canonicalize_url(url: str) -> str:
    """Normalize a URL for duplicate detection; keep meaningful query values."""
    if not isinstance(url, str) or not url.strip():
        return ""

    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return ""

    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        return ""

    scheme = parts.scheme.lower()
    host = parts.hostname.lower().removeprefix("www.")
    try:
        port = parts.port
    except ValueError:
        return ""
    netloc = host
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"

    filtered_params = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        key_lower = key.lower()
        if key_lower.startswith("utm_") or key_lower in TRACKING_PARAMS:
            continue
        filtered_params.append((key, value))

    path = parts.path or "/"
    normalized_query = urlencode(filtered_params, doseq=True)
    return urlunsplit((scheme, netloc, path, normalized_query, ""))


def clean_text(value: str, max_chars: int | None = None) -> str:
    """Remove HTML fragments and normalize whitespace in search snippets."""
    if not value:
        return ""
    decoded = html.unescape(value)
    soup = BeautifulSoup(decoded, "html.parser")
    text = " ".join(soup.get_text(" ", strip=True).split())
    if max_chars is not None and len(text) > max_chars:
        return text[:max_chars].rstrip() + " …"
    return text


def parse_date_value(value: str | None) -> date | None:
    """Parse common ISO, RFC, and written publication-date formats."""
    if not value:
        return None

    candidate = value.strip()
    if not candidate:
        return None

    try:
        iso_candidate = candidate.replace("Z", "+00:00")
        return datetime.fromisoformat(iso_candidate).date()
    except ValueError:
        pass

    try:
        parsed_rfc = parsedate_to_datetime(candidate)
        return parsed_rfc.date()
    except (TypeError, ValueError, OverflowError):
        pass

    formats = (
        "%B %d, %Y",
        "%b %d, %Y",
        "%B %d %Y",
        "%b %d %Y",
        "%d %B %Y",
        "%d %b %Y",
        "%B %Y",
        "%b %Y",
        "%Y/%m/%d",
        "%d-%m-%Y",
    )
    for fmt in formats:
        try:
            return datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue

    return None


def publication_freshness(value: str | None, today: date, window_days: int = 365) -> str:
    """Classify a metadata date without guessing when no date is available."""
    parsed = parse_date_value(value)
    if not value:
        return "Publication date not found in page metadata"
    if parsed is None:
        return "Publication date found but format not recognized"
    if parsed > today:
        return "Future date in metadata — manual check required"
    if parsed >= today - timedelta(days=window_days):
        return f"Recent metadata date (within {window_days} days)"
    return f"Older metadata date (more than {window_days} days)"


def extract_date_mentions(text: str) -> set[date]:
    """Extract recognizable full dates and month/year mentions from text."""
    found: set[date] = set()
    if not text:
        return found

    for pattern in DATE_PATTERNS:
        for match in pattern.findall(text):
            parsed = parse_date_value(match)
            if parsed:
                found.add(parsed)

    return found


def check_report_citations(report: str, known_source_ids: set[str]) -> dict[str, object]:
    """Check that report citation markers refer to registered sources.

    This checks citation IDs only. It does not prove that a cited page
    semantically supports the statement next to the citation.
    """
    used_ids: set[str] = set()
    for group in re.findall(r"\[(S\d+(?:\s*[,;]\s*S\d+)*)\]", report or ""):
        used_ids.update(re.findall(r"S\d+", group))
    unknown_ids = sorted(used_ids - known_source_ids)
    unused_ids = sorted(known_source_ids - used_ids)
    return {
        "used_ids": sorted(used_ids),
        "unknown_ids": unknown_ids,
        "unused_ids": unused_ids,
        "has_citations": bool(used_ids),
    }


def check_report_dates(report: str, source_records: list[dict], today: date) -> list[str]:
    """Flag report dates not found in captured source text or metadata.

    This is a conservative text check, not full fact verification. A date
    can be valid but still be flagged when the source expresses it in a
    different format.
    """
    source_text_parts: list[str] = []
    for source in source_records:
        source_text_parts.extend(
            [
                str(source.get("snippet") or ""),
                str(source.get("content") or ""),
                str(source.get("published_date") or ""),
                str(source.get("modified_date") or ""),
            ]
        )
    all_source_text = " ".join(source_text_parts)
    supported_dates = extract_date_mentions(all_source_text)

    # The runtime date is supplied by the application and is safe to use.
    supported_dates.add(today)

    flagged: list[str] = []
    for mentioned in sorted(extract_date_mentions(report or "")):
        if mentioned not in supported_dates:
            flagged.append(mentioned.isoformat())

    # Also check year-only claims such as "in 2024".
    years_in_report = set(re.findall(r"\b20\d{2}\b", report or ""))
    years_in_sources = set(re.findall(r"\b20\d{2}\b", all_source_text))
    years_in_sources.add(str(today.year))
    for year in sorted(years_in_report - years_in_sources):
        flagged.append(f"year {year}")

    return sorted(set(flagged))


def safe_json_loads(value: str | dict | list) -> object:
    """Parse JSON tool output. Return the original value if already decoded."""
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return {"ok": False, "error": "Tool returned non-JSON output", "raw": value[:500]}


def build_source_register(source_records: list[dict], today: date) -> str:
    """Build the source list from application records, not LLM-generated URLs."""
    lines = ["\n\n========== SOURCE REGISTER =========="]
    if not source_records:
        lines.append("No source records were collected.")
        return "\n".join(lines)

    for source in source_records:
        source_id = source.get("source_id", "S?")
        title = source.get("title") or "Title not available"
        url = source.get("url") or "URL not available"
        published = source.get("published_date") or "Not found in page metadata"
        modified = source.get("modified_date") or "Not found in page metadata"
        freshness = publication_freshness(source.get("published_date"), today)
        status = source.get("read_status", "search result only")
        domain = source.get("domain") or "Unknown domain"

        lines.extend(
            [
                f"\n[{source_id}] {title}",
                f"URL: {url}",
                f"Domain: {domain}",
                f"Page status: {status}",
                f"Publication date: {published}",
                f"Modified date: {modified}",
                f"Date assessment: {freshness}",
            ]
        )

    return "\n".join(lines)


def current_utc_timestamp() -> str:
    """Return an ISO UTC timestamp for provenance records."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
