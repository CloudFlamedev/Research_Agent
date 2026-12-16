"""Web search tool for the AI Research Agent."""

from __future__ import annotations

import json
import time

from ddgs import DDGS
from langchain_core.tools import tool

from app.research_quality import canonicalize_url, clean_text


MAX_RESULTS_HARD_LIMIT = 5
SNIPPET_CHARS = 280
SEARCH_TIMEOUT_SECONDS = 10


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web and return source URLs, titles, and short snippets.

    Use this tool to discover sources. Search snippets are not verified evidence.
    Include the current year in queries for current research.
    """
    started = time.monotonic()
    query = (query or "").strip()

    if not query:
        return json.dumps({
            "ok": False,
            "error": "Search query is empty.",
            "results": [],
        })

    try:
        requested = int(max_results)
    except (TypeError, ValueError):
        requested = MAX_RESULTS_HARD_LIMIT

    limit = max(1, min(requested, MAX_RESULTS_HARD_LIMIT))

    try:
        # Let ddgs select an available backend. This avoids waiting for
        # separate Google and Bing calls in sequence.
        ddgs = DDGS(timeout=SEARCH_TIMEOUT_SECONDS)
        raw_results = ddgs.text(
            query=query,
            region="in-en",
            safesearch="moderate",
            max_results=limit,
            backend="auto",
        )

        normalized_results = []
        seen_urls = set()

        for item in raw_results or []:
            title = clean_text(str(item.get("title") or "Untitled source"), 180)
            url = str(item.get("href") or item.get("url") or "").strip()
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

            normalized_results.append({
                "title": title,
                "url": url,
                "canonical_url": canonical_url,
                "snippet": snippet,
                "search_date_hint": str(published_hint)[:80] if published_hint else "",
            })

            if len(normalized_results) >= limit:
                break

        return json.dumps({
            "ok": True,
            "query": query,
            "backend": "auto",
            "result_count": len(normalized_results),
            "results": normalized_results,
            "elapsed_seconds": round(time.monotonic() - started, 2),
            "note": "Search snippets are discovery aids, not verified article content.",
        }, ensure_ascii=False)

    except Exception as error:
        return json.dumps({
            "ok": False,
            "query": query,
            "error_type": type(error).__name__,
            "error": str(error)[:600],
            "elapsed_seconds": round(time.monotonic() - started, 2),
            "results": [],
        }, ensure_ascii=False)
