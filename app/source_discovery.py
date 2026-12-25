"""Search node: discover and rank source URLs."""

import time

from app.research_quality import safe_json_loads, canonicalize_url
from app.tools.research_tools import web_search
from app.source_quality import score_source, get_date_scope
from app.research_config import MAX_SEARCH_RESULTS


def _parse_result(raw_result):
    if isinstance(raw_result, dict):
        return raw_result
    if isinstance(raw_result, str):
        parsed = safe_json_loads(raw_result)
        if isinstance(parsed, dict):
            return parsed
    return {"ok": False, "error": "Search returned an invalid response.", "results": []}


def search_sources_node(state: dict):
    print("\n[SEARCH] Searching the web...")
    started = time.monotonic()
    date_scope = get_date_scope(state["topic"])

    print("[SEARCH] Date filter:", date_scope["description"])

    try:
        raw_result = web_search.invoke({
            "query": state["topic"],
            "max_results": MAX_SEARCH_RESULTS,
        })
        payload = _parse_result(raw_result)
    except Exception as error:
        payload = {"ok": False, "error": str(error), "results": []}

    if not payload.get("ok", False):
        print("[SEARCH] Failed:", payload.get("error", "Unknown error"))

    sources = []
    seen_urls = set()

    for item in payload.get("results", []):
        if not isinstance(item, dict):
            continue

        url = str(item.get("url") or "").strip()
        canonical = canonicalize_url(item.get("canonical_url") or url)

        if not url or not canonical or canonical in seen_urls:
            continue

        seen_urls.add(canonical)

        source = {
            "source_id": f"S{len(sources) + 1}",
            "title": item.get("title") or "Untitled source",
            "url": url,
            "canonical_url": canonical,
            "snippet": item.get("snippet") or "",
            "search_date_hint": item.get("search_date_hint") or "",
            "published_date": None,
            "modified_date": None,
            "http_status": None,
            "content": "",
            "status": "discovered",
            "research_status": "not_read",
            "research_eligible": False,
            "read_error": "",
            "read_elapsed_seconds": None,
        }
        source.update(score_source(url, source["title"], source["snippet"]))
        sources.append(source)

        if len(sources) >= MAX_SEARCH_RESULTS:
            break

    # Read stronger publisher categories first. Scores are heuristic only.
    sources.sort(
        key=lambda item: item.get("quality_score", 0),
        reverse=True,
    )

    print(f"[SEARCH] Found {len(sources)} unique source(s).")
    print(f"[SEARCH] Time: {time.monotonic() - started:.2f} seconds.")

    return {
        "date_scope": date_scope,
        "sources": sources,
        "read_attempts": 0,
        "successful_reads": 0,
        "eligible_sources": 0,
    }
