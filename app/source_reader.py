"""Parallel webpage-reading node."""

import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.research_quality import safe_json_loads, canonicalize_url
from app.tools.web_reader_tool import web_reader
from app.source_quality import assess_publication_date
from app.research_config import (
    MAX_READ_ATTEMPTS,
    TARGET_ELIGIBLE_SOURCES,
    PARALLEL_READ_WORKERS,
    MIN_CONTENT_CHARS,
)


def _parse_result(raw_result):
    if isinstance(raw_result, dict):
        return raw_result
    if isinstance(raw_result, str):
        parsed = safe_json_loads(raw_result)
        if isinstance(parsed, dict):
            return parsed
    return {"ok": False, "error": "Reader returned an invalid response."}


def _read_one_source(source: dict, date_scope: dict) -> dict:
    """Read and classify one source. Safe to call in a worker thread."""
    result = dict(source)
    result["status"] = "reading"
    started = time.monotonic()

    try:
        raw_result = web_reader.invoke({"url": result["url"]})
        payload = _parse_result(raw_result)
        elapsed = round(time.monotonic() - started, 2)
        result["read_elapsed_seconds"] = elapsed

        if payload.get("ok") is not True:
            result["status"] = "read_failed"
            result["read_error"] = (
                payload.get("error")
                or payload.get("error_type")
                or "Reader returned an unsuccessful response."
            )
            result["http_status"] = payload.get("http_status")
            return result

        content = str(payload.get("content") or "").strip()
        result["title"] = payload.get("title") or result.get("title")
        result["url"] = payload.get("url") or result.get("url")
        result["canonical_url"] = canonicalize_url(result["url"])
        result["published_date"] = payload.get("published_date")
        result["modified_date"] = payload.get("modified_date")
        result["http_status"] = payload.get("http_status")
        result["content"] = content

        if len(content) < MIN_CONTENT_CHARS:
            result["status"] = "empty_content"
            result["read_error"] = (
                f"Only {len(content)} characters extracted; "
                f"minimum is {MIN_CONTENT_CHARS}."
            )
            return result

        result["status"] = "read"
        result["read_error"] = ""

        date_result = assess_publication_date(
            result.get("published_date"),
            date_scope,
        )
        result.update(date_result)
        result["research_eligible"] = bool(
            date_result["research_eligible_by_date"]
        )
        result["research_status"] = (
            "eligible" if result["research_eligible"]
            else date_result["date_status"]
        )

        return result

    except Exception as error:
        result["status"] = "read_failed"
        result["read_elapsed_seconds"] = round(time.monotonic() - started, 2)
        result["read_error"] = f"{type(error).__name__}: {error}"
        return result


def read_sources_node(state: dict):
    """Read pages in batches, in parallel, until enough eligible sources exist."""
    print("\n[READER] Reading sources in parallel...")

    sources = [dict(source) for source in state.get("sources", [])]
    by_id = {source["source_id"]: source for source in sources}
    candidates = [
        source for source in sources
        if source.get("status") == "discovered"
    ]

    read_attempts = 0
    workers = max(1, PARALLEL_READ_WORKERS)

    for start in range(0, min(len(candidates), MAX_READ_ATTEMPTS), workers):
        eligible_count = sum(
            1 for source in by_id.values()
            if source.get("status") == "read"
            and source.get("research_eligible") is True
        )
        if eligible_count >= TARGET_ELIGIBLE_SOURCES:
            print("[READER] Date-eligible source target reached.")
            break

        batch = candidates[start:start + workers]
        batch = batch[:MAX_READ_ATTEMPTS - read_attempts]
        if not batch:
            break

        print(
            f"\n[READER] Starting {len(batch)} page(s) "
            f"with up to {workers} workers."
        )

        completed = {}
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_map = {
                executor.submit(
                    _read_one_source,
                    source,
                    state["date_scope"],
                ): source["source_id"]
                for source in batch
            }

            for future in as_completed(future_map):
                source_id = future_map[future]
                try:
                    completed[source_id] = future.result()
                except Exception as error:
                    failed = dict(by_id[source_id])
                    failed["status"] = "read_failed"
                    failed["read_error"] = f"{type(error).__name__}: {error}"
                    completed[source_id] = failed

        # Print results in the same order as the search results.
        for source in batch:
            source_id = source["source_id"]
            updated = completed[source_id]
            by_id[source_id] = updated
            read_attempts += 1

            if updated.get("status") == "read":
                print(
                    f"[READER] {source_id}: READ "
                    f"({len(updated.get('content', ''))} chars, "
                    f"{updated.get('read_elapsed_seconds')}s); "
                    f"date={updated.get('date_status')}; "
                    f"eligible={updated.get('research_eligible')}"
                )
            else:
                print(
                    f"[READER] {source_id}: {updated.get('status')} - "
                    f"{updated.get('read_error', 'No details')}"
                )

    updated_sources = [by_id[source["source_id"]] for source in sources]
    successful_reads = sum(
        1 for source in updated_sources if source.get("status") == "read"
    )
    eligible_sources = sum(
        1 for source in updated_sources
        if source.get("status") == "read"
        and source.get("research_eligible") is True
    )

    print(
        f"\n[READER] Attempts: {read_attempts}; extracted: {successful_reads}; "
        f"date-eligible: {eligible_sources}."
    )

    return {
        "sources": updated_sources,
        "read_attempts": read_attempts,
        "successful_reads": successful_reads,
        "eligible_sources": eligible_sources,
    }
