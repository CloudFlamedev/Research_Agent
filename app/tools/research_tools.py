"""Search tool for the AI Research Agent."""

from __future__ import annotations

import json

from ddgs import DDGS
from langchain_core.tools import tool

from app.research_quality import canonicalize_url, clean_text


MAX_RESULTS_HARD_LIMIT = 5
SNIPPET_CHARS = 280


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web for recent, relevant sources about a research topic.

    Use this first when the user asks for current information or research.
    Return a compact list with title, URL, and a short search-result snippet.
    For latest/current topics, include the current year in the search query.
    """
    query = (query or "").strip()
    if not query:
        return json.dumps({"ok": False, "error": "Search query is empty."})

    try:
        requested = int(max_results)
    except (TypeError, ValueError):
        requested = MAX_RESULTS_HARD_LIMIT
    limit = max(1, min(requested, MAX_RESULTS_HARD_LIMIT))

    try:
        # Google was confirmed to work in this project environment.
        results = DDGS(timeout=20).text(
            query=query,
            region="in-en",
            safesearch="moderate",
            max_results=limit,
            backend="google",
        )
    except Exception as google_error:
        # Try Bing as a fallback. Do not silently return an empty result.
        try:
            results = DDGS(timeout=20).text(
                query=query,
                region="in-en",
                safesearch="moderate",
                max_results=limit,
                backend="bing",
            )
        except Exception as bing_error:
            return json.dumps(
                {
                    "ok": False,
                    "error": "Both Google and Bing search backends failed.",
                    "google_error": str(google_error)[:300],
                    "bing_error": str(bing_error)[:300],
                },
                ensure_ascii=False,
            )

    normalized_results = []
    seen_urls = set()

    for item in results or []:
        title = clean_text(str(item.get("title") or "Untitled source"), 180)
        url = str(item.get("href") or item.get("url") or "").strip()
        canonical_url = canonicalize_url(url)
        snippet = clean_text(str(item.get("body") or item.get("snippet") or ""), SNIPPET_CHARS)

        if not canonical_url or canonical_url in seen_urls:
            continue
        seen_urls.add(canonical_url)

        published_hint = (
            item.get("published")
            or item.get("publishedDate")
            or item.get("date")
            or ""
        )

        normalized_results.append(
            {
                "title": title,
                "url": url,
                "canonical_url": canonical_url,
                "snippet": snippet,
                "search_date_hint": str(published_hint)[:80] if published_hint else "",
            }
        )

        if len(normalized_results) >= limit:
            break

    return json.dumps(
        {
            "ok": True,
            "query": query,
            "backend": "google (with bing fallback on error)",
            "result_count": len(normalized_results),
            "results": normalized_results,
            "note": "Search snippets are discovery aids, not verified article content.",
        },
        ensure_ascii=False,
    )
