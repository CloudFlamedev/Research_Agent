"""Web search tool for the AI Research Agent.

Tries supported DDGS backends one at a time.
Returns the first backend that provides usable results.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from ddgs import DDGS
from langchain_core.tools import tool

from app.research_quality import canonicalize_url, clean_text


MAX_RESULTS_HARD_LIMIT = 7
SNIPPET_CHARS = 280
SEARCH_TIMEOUT_SECONDS = 6

# Use only valid ddgs text backends (google/bing are unavailable in ddgs 9.x
# and silently trigger random 'auto' fallbacks). Order by reliability.
SEARCH_BACKENDS = ("yahoo", "brave", "duckduckgo", "mojeek", "startpage")
NEWS_BACKENDS = ("bing", "duckduckgo", "yahoo")
SEARCH_REGION = "us-en"

_AD_REDIRECT_MARKERS = (
    "bing.com/aclick",
    "googleadservices.com",
    "doubleclick.net",
)


def _clean_search_query(query: str) -> str:
    """Normalize whitespace and strip trailing punctuation that breaks scrapers."""
    cleaned = " ".join((query or "").split())
    return re.sub(r"[.!?;:,]+$", "", cleaned).strip()


def _is_ad_redirect(url: str) -> bool:
    lowered = (url or "").lower()
    return any(marker in lowered for marker in _AD_REDIRECT_MARKERS)


def _normalize_results(raw_results: list[dict[str, Any]], limit: int) -> list[dict[str, str]]:
    """Convert DDGS results into the stable format used by graph.py."""
    normalized = []
    seen_urls = set()

    for item in raw_results or []:
        if not isinstance(item, dict):
            continue

        title = clean_text(str(item.get("title") or "Untitled source"), 180)
        url = str(item.get("href") or item.get("url") or "").strip()
        if not url or _is_ad_redirect(url):
            continue

        canonical_url = canonicalize_url(url)
        snippet = clean_text(
            str(item.get("body") or item.get("snippet") or ""),
            SNIPPET_CHARS,
        )

        if not canonical_url or canonical_url in seen_urls:
            continue

        seen_urls.add(canonical_url)

        published_hint = (
            item.get("published")
            or item.get("publishedDate")
            or item.get("date")
            or ""
        )

        normalized.append({
            "title": title,
            "url": url,
            "canonical_url": canonical_url,
            "snippet": snippet,
            "search_date_hint": str(published_hint)[:80] if published_hint else "",
        })

        if len(normalized) >= limit:
            break

    return normalized


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web for sources about a research topic.

    Search snippets help discover sources. They are not verified webpage content.
    """
    total_started = time.monotonic()
    raw_query = (query or "").strip()
    query = _clean_search_query(raw_query)

    if not query:
        return json.dumps({
            "ok": False,
            "query": raw_query,
            "error_type": "InvalidQuery",
            "error": "Search query is empty.",
            "results": [],
        }, ensure_ascii=False)

    try:
        requested = int(max_results)
    except (TypeError, ValueError):
        requested = 5

    limit = max(1, min(requested, MAX_RESULTS_HARD_LIMIT))
    backend_errors = []

    def _run_search(search_type: str, backends: tuple[str, ...]) -> dict[str, Any] | None:
        for backend in backends:
            backend_started = time.monotonic()
            label = f"{search_type}:{backend}"
            print(f"[SEARCH] Trying backend: {label}")

            try:
                ddgs = DDGS(timeout=SEARCH_TIMEOUT_SECONDS)

                if search_type == "news":
                    raw_results = ddgs.news(
                        query=query,
                        region=SEARCH_REGION,
                        safesearch="moderate",
                        max_results=limit,
                        backend=backend,
                    )
                else:
                    raw_results = ddgs.text(
                        query=query,
                        region=SEARCH_REGION,
                        safesearch="moderate",
                        max_results=limit,
                        backend=backend,
                    )

                normalized = _normalize_results(raw_results or [], limit)
                backend_elapsed = round(time.monotonic() - backend_started, 2)

                if normalized:
                    total_elapsed = round(time.monotonic() - total_started, 2)
                    print(
                        f"[SEARCH] Backend '{label}' returned "
                        f"{len(normalized)} result(s) in {backend_elapsed}s."
                    )

                    return {
                        "ok": True,
                        "query": query,
                        "backend": label,
                        "result_count": len(normalized),
                        "results": normalized,
                        "elapsed_seconds": total_elapsed,
                        "backend_errors": backend_errors,
                        "note": (
                            "Search snippets are discovery aids, not verified "
                            "article content."
                        ),
                    }

                backend_errors.append({
                    "backend": label,
                    "error_type": "NoResults",
                    "error": "Backend returned no usable results.",
                    "elapsed_seconds": backend_elapsed,
                })
                print(
                    f"[SEARCH] Backend '{label}' returned no usable results "
                    f"({backend_elapsed}s)."
                )

            except Exception as error:
                backend_elapsed = round(time.monotonic() - backend_started, 2)
                backend_errors.append({
                    "backend": label,
                    "error_type": type(error).__name__,
                    "error": str(error)[:400],
                    "elapsed_seconds": backend_elapsed,
                })
                print(
                    f"[SEARCH] Backend '{label}' failed: "
                    f"{type(error).__name__}: {error} "
                    f"({backend_elapsed}s)"
                )
        return None

    # For recency queries, try news backends first (faster and date-stamped),
    # then fall back to text backends. Otherwise try text first, then news.
    is_recency_query = bool(
        re.search(r"\b(latest|recent|current|newest|today|this year|developments|news)\b", query, re.I)
    )
    if is_recency_query:
        search_plan = [("news", NEWS_BACKENDS), ("text", SEARCH_BACKENDS)]
    else:
        search_plan = [("text", SEARCH_BACKENDS), ("news", NEWS_BACKENDS)]

    hit = None
    for idx, (search_type, backends) in enumerate(search_plan):
        if idx > 0:
            print(f"[SEARCH] Previous backends returned no usable results; trying {search_type} backends...")
        hit = _run_search(search_type, backends)
        if hit is not None:
            break

    if hit is not None:
        return json.dumps(hit, ensure_ascii=False)

    total_elapsed = round(time.monotonic() - total_started, 2)

    return json.dumps({
        "ok": False,
        "query": query,
        "error_type": "AllSearchBackendsFailed",
        "error": "No configured search backend returned usable results.",
        "results": [],
        "elapsed_seconds": total_elapsed,
        "backend_errors": backend_errors,
    }, ensure_ascii=False)
