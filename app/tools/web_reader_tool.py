"""Webpage reader with publication-date metadata extraction."""

from __future__ import annotations

import ipaddress
import json
import socket
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from langchain_core.tools import tool


MAX_HTML_BYTES = 1_500_000
MAX_PAGE_TEXT_CHARS = 1_400
CONNECT_TIMEOUT = 5
READ_TIMEOUT = 8


def _validate_public_http_url(url: str) -> None:
    """Allow public HTTP(S) URLs only; reject local/private network targets."""
    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https URLs are allowed.")

    host = parsed.hostname
    if not host:
        raise ValueError("URL has no hostname.")

    host_lower = host.lower().rstrip(".")
    if host_lower in {"localhost", "localhost.localdomain"} or host_lower.endswith(".local"):
        raise ValueError("Local network hostnames are not allowed.")

    try:
        ip = ipaddress.ip_address(host_lower)
        if not ip.is_global:
            raise ValueError("Private, loopback, or reserved IP addresses are not allowed.")
        return
    except ValueError as error:
        if "not allowed" in str(error):
            raise

    try:
        addresses = socket.getaddrinfo(
            host_lower,
            parsed.port or (443 if parsed.scheme == "https" else 80),
        )
    except socket.gaierror as error:
        raise ValueError(f"Could not resolve source hostname: {host_lower}") from error

    if not addresses:
        raise ValueError("Source hostname did not resolve to an IP address.")

    for address_info in addresses:
        ip = ipaddress.ip_address(address_info[4][0])
        if not ip.is_global:
            raise ValueError("Source resolved to a private or reserved IP address.")


def _walk_jsonld_dates(value, collected: dict[str, str]) -> None:
    if isinstance(value, list):
        for item in value:
            _walk_jsonld_dates(item, collected)
    elif isinstance(value, dict):
        for key, output_key in (
            ("datePublished", "published_date"),
            ("dateModified", "modified_date"),
        ):
            candidate = value.get(key)
            if candidate and not collected.get(output_key):
                collected[output_key] = str(candidate)[:100]

        for nested in value.values():
            if isinstance(nested, (dict, list)):
                _walk_jsonld_dates(nested, collected)


def _extract_dates(soup: BeautifulSoup, headers: dict) -> dict[str, str]:
    dates = {"published_date": "", "modified_date": ""}

    meta_keys = {
        "article:published_time": "published_date",
        "datepublished": "published_date",
        "date": "published_date",
        "pubdate": "published_date",
        "parsely-pub-date": "published_date",
        "article:modified_time": "modified_date",
        "datemodified": "modified_date",
        "last-modified": "modified_date",
    }

    for meta in soup.find_all("meta"):
        key = (
            meta.get("property")
            or meta.get("name")
            or meta.get("itemprop")
            or ""
        ).strip().lower()
        content = (meta.get("content") or "").strip()
        target = meta_keys.get(key)

        if target and content and not dates[target]:
            dates[target] = content[:100]

    for time_tag in soup.find_all("time"):
        value = (
            time_tag.get("datetime")
            or time_tag.get_text(" ", strip=True)
        ).strip()

        if value and not dates["published_date"]:
            dates["published_date"] = value[:100]
            break

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text()
        if not raw:
            continue

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue

        _walk_jsonld_dates(parsed, dates)

    if not dates["modified_date"]:
        dates["modified_date"] = headers.get("Last-Modified", "")[:100]

    return dates


def _read_limited_response(response: requests.Response) -> str:
    chunks = []
    total = 0

    for chunk in response.iter_content(chunk_size=64 * 1024):
        if not chunk:
            continue

        remaining = MAX_HTML_BYTES - total
        if remaining <= 0:
            break

        chunks.append(chunk[:remaining])
        total += min(len(chunk), remaining)

        if len(chunk) > remaining:
            break

    response.encoding = (
        response.encoding
        or response.apparent_encoding
        or "utf-8"
    )

    return b"".join(chunks).decode(response.encoding, errors="replace")


@tool
def web_reader(url: str) -> str:
    """Read an HTTP(S) HTML webpage and extract its main text and date metadata.

    This version does not parse PDF files. It returns a clear unsupported-content
    response for PDFs and other non-HTML content.
    """
    started = time.monotonic()
    url = (url or "").strip()

    if not url:
        return json.dumps({"ok": False, "error": "URL is empty."})

    try:
        _validate_public_http_url(url)

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml",
        }

        with requests.get(
            url,
            headers=headers,
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
            stream=True,
            allow_redirects=True,
        ) as response:
            response.raise_for_status()

            final_url = response.url
            _validate_public_http_url(final_url)

            content_type = response.headers.get("Content-Type", "").lower()

            if "application/pdf" in content_type or final_url.lower().endswith(".pdf"):
                return json.dumps({
                    "ok": False,
                    "url": final_url,
                    "error_type": "UnsupportedContentType",
                    "error": "This reader currently supports HTML pages, not PDF files.",
                    "content_type": content_type,
                    "elapsed_seconds": round(time.monotonic() - started, 2),
                }, ensure_ascii=False)

            if content_type and not any(
                kind in content_type
                for kind in ("text/html", "application/xhtml+xml", "text/plain")
            ):
                return json.dumps({
                    "ok": False,
                    "url": final_url,
                    "error_type": "UnsupportedContentType",
                    "error": f"Unsupported content type: {content_type}",
                    "content_type": content_type,
                    "elapsed_seconds": round(time.monotonic() - started, 2),
                }, ensure_ascii=False)

            html_text = _read_limited_response(response)
            status_code = response.status_code
            response_headers = dict(response.headers)

        soup = BeautifulSoup(html_text, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else "Title not available"
        date_fields = _extract_dates(soup, response_headers)

        for tag in soup([
            "script", "style", "noscript", "svg", "nav",
            "footer", "header", "form",
        ]):
            tag.decompose()

        main_area = soup.find("article") or soup.find("main") or soup.body or soup
        content = " ".join(main_area.get_text(" ", strip=True).split())
        was_truncated = len(content) > MAX_PAGE_TEXT_CHARS
        content = content[:MAX_PAGE_TEXT_CHARS].rstrip()

        if len(content) < 200:
            return json.dumps({
                "ok": False,
                "url": final_url,
                "title": title[:200],
                "http_status": status_code,
                "error_type": "InsufficientExtractedContent",
                "error": f"Only {len(content)} characters were extracted.",
                "content": content,
                "published_date": date_fields["published_date"] or None,
                "modified_date": date_fields["modified_date"] or None,
                "elapsed_seconds": round(time.monotonic() - started, 2),
            }, ensure_ascii=False)

        return json.dumps({
            "ok": True,
            "url": final_url,
            "title": title[:200],
            "http_status": status_code,
            "content_type": response_headers.get("Content-Type", ""),
            "published_date": date_fields["published_date"] or None,
            "modified_date": date_fields["modified_date"] or None,
            "date_note": (
                "Dates are extracted from page metadata or time elements. "
                "They are not inferred."
            ),
            "extracted_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "content": content,
            "content_truncated": was_truncated,
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }, ensure_ascii=False)

    except Exception as error:
        return json.dumps({
            "ok": False,
            "url": url,
            "error_type": type(error).__name__,
            "error": str(error)[:500],
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }, ensure_ascii=False)
