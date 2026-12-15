"""Source-aware AI Research Agent.

Run from the project root:
    python -m app.main

The agent searches once, reads up to two distinct source domains, extracts
publication metadata, and generates a source-grounded report. Search snippets
are treated as discovery hints, not as verified article content.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from groq import APIStatusError
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from app.llm.llm import llm
from app.research_quality import (
    build_source_register,
    canonicalize_url,
    check_report_citations,
    check_report_dates,
    current_utc_timestamp,
    publication_freshness,
    safe_json_loads,
)
from app.tools.research_tools import web_search
from app.tools.web_reader_tool import web_reader


# ---------------------------------------------------------------------
# Hard limits. These are application controls, not model instructions.
# ---------------------------------------------------------------------
MAX_ITERATIONS = 4
MAX_SEARCH_CALLS = 1
MAX_SEARCH_RESULTS = 5
MAX_PAGES_TO_READ = 2
MAX_PAGE_READS_PER_DOMAIN = 1
MAX_SNIPPET_CHARS = 220
MAX_PAGE_TEXT_CHARS = 1_400
MAX_SYNTHESIS_SOURCE_CHARS = 1_250
MAX_SYNTHESIS_INPUT_CHARS = 5_500
FRESHNESS_WINDOW_DAYS = 365

TOOLS = [web_search, web_reader]
TOOLS_BY_NAME = {tool.name: tool for tool in TOOLS}
LLM_WITH_TOOLS = llm.bind_tools(TOOLS)

TODAY = datetime.now(ZoneInfo("Asia/Kolkata")).date()
TODAY_TEXT = TODAY.isoformat()

SYSTEM_PROMPT = f"""
You are an evidence-first AI Research Assistant.

Today's date is {TODAY_TEXT} (Asia/Kolkata).

Research workflow:
1. For current or latest topics, use web_search. Include {TODAY.year} in the
   query when it helps find current material.
2. Read up to two relevant webpages using web_reader.
3. Prefer different source domains. Do not read the same URL twice.
4. Use only URLs returned by web_search.
5. Search snippets are leads, not verified article evidence.
6. Do not invent release numbers, dates, quotations, facts, or source URLs.
7. Distinguish the webpage publication date from the date of an event
   described by that webpage.
8. If a page's publication date is not stated in the page metadata, say
   "not found in page metadata". Do not guess a date from context.
9. Cite factual findings with source IDs such as [S1] or [S2].
10. If a source is old, missing a date, or could not be read, state that limit.
11. Stop when sufficient evidence is available or the tool limits are reached.

Do not write the final report until you have searched and attempted to read
at least one relevant page, unless the tools fail. The application will build
the source register from captured URLs. Do not invent a separate source list.
""".strip()


def _print_groq_error(error: APIStatusError) -> None:
    status = getattr(error, "status_code", "unknown")
    message = str(error)
    lowered = message.lower()

    print(f"Groq API request failed (HTTP {status}).")
    if status == 413 or "tokens per minute" in lowered:
        print(
            "The request exceeded the provider's request-size or token-per-minute "
            "limit. Reduce MAX_PAGE_TEXT_CHARS, MAX_PAGES_TO_READ, or retry "
            "after the rate-limit window resets."
        )
    elif status == 429:
        print("The provider rate limit was reached. Retry after its reset window.")
    print(f"Provider message: {message[:900]}")


def _tool_payload(value: Any) -> dict:
    parsed = safe_json_loads(value)
    if isinstance(parsed, dict):
        return parsed
    return {"ok": False, "error": "Tool returned an unexpected response format."}


def _domain(url: str) -> str:
    host = urlparse(url).hostname or "unknown-domain"
    return host.lower().removeprefix("www.")


def _compact_search_payload(payload: dict, sources: list[dict]) -> str:
    compact = {
        "ok": payload.get("ok", False),
        "query": payload.get("query"),
        "results": [
            {
                "source_id": source["source_id"],
                "title": source["title"],
                "url": source["url"],
                "snippet": source["snippet"][:MAX_SNIPPET_CHARS],
                "domain": source["domain"],
            }
            for source in sources
        ],
        "instruction": "Choose source URLs from this list for web_reader.",
    }
    return json.dumps(compact, ensure_ascii=False)


def _compact_reader_payload(source: dict) -> str:
    compact = {
        "ok": source.get("read_status") == "read",
        "source_id": source["source_id"],
        "title": source.get("title"),
        "url": source.get("url"),
        "published_date": source.get("published_date"),
        "modified_date": source.get("modified_date"),
        "content": (source.get("content") or "")[:MAX_PAGE_TEXT_CHARS],
        "instruction": (
            "Cite factual details from this page using its source ID. "
            "Do not infer an unreported publication date."
        ),
    }
    return json.dumps(compact, ensure_ascii=False)


def _make_final_report(topic: str, sources: list[dict]) -> str:
    """Synthesize from a compact evidence packet, not the full tool history."""
    evidence = []
    for source in sources:
        evidence.append(
            {
                "source_id": source["source_id"],
                "title": source.get("title"),
                "url": source.get("url"),
                "domain": source.get("domain"),
                "read_status": source.get("read_status"),
                "publication_date_metadata": source.get("published_date"),
                "modified_date_metadata": source.get("modified_date"),
                "search_snippet": source.get("snippet", "")[:MAX_SNIPPET_CHARS],
                "page_excerpt": source.get("content", "")[:MAX_SYNTHESIS_SOURCE_CHARS],
            }
        )

    payload = {
        "research_topic": topic,
        "current_date": TODAY_TEXT,
        "evidence": evidence,
    }
    evidence_json = json.dumps(payload, ensure_ascii=False)
    if len(evidence_json) > MAX_SYNTHESIS_INPUT_CHARS:
        evidence_json = evidence_json[:MAX_SYNTHESIS_INPUT_CHARS] + " [EVIDENCE PACKET TRUNCATED]"

    system_prompt = f"""
You write concise research reports from supplied evidence only.
Today's date is {TODAY_TEXT}.

Rules:
- Do not use your background knowledge to add unprovided current facts.
- Use [S1], [S2], etc. for factual claims. Use only IDs in the evidence packet.
- Cite every key factual bullet or paragraph.
- Do not output raw URLs or create a Sources section. The application adds
  the source register using captured URLs.
- Do not call an old release the latest unless the evidence explicitly proves
  it is the latest release as of {TODAY_TEXT}.
- Do not confuse the page publication date, modified date, and event date.
- If the date is absent, write "not stated in page metadata".
- If sources conflict, describe the conflict and cite both sources.
- If evidence is only a search snippet, label the claim as snippet-level and
  do not present it as verified page content.
- If the evidence is insufficient, say so instead of filling gaps.

Use these sections:
1. Executive summary
2. Key findings (with [S#] citations)
3. Source freshness and dates
4. Limitations
""".strip()

    response = llm.invoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(
                content=(
                    "Prepare the research report from this evidence packet. "
                    "Do not add unsupported facts.\n\n" + evidence_json
                )
            ),
        ]
    )
    content = response.content
    if isinstance(content, str):
        return content
    return json.dumps(content, ensure_ascii=False, default=str)


def run_research(topic: str) -> None:
    source_by_url: dict[str, dict] = {}
    search_calls = 0
    pages_read = 0
    read_domains: set[str] = set()
    attempted_urls: set[str] = set()
    loop_stopped_reason = ""
    final_text = ""

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=f"Research this topic: {topic}"),
    ]

    print(f"\nResearch topic: {topic}")
    print(f"Current date: {TODAY_TEXT}")

    for iteration in range(MAX_ITERATIONS):
        print(f"\nAgent iteration: {iteration + 1}/{MAX_ITERATIONS}")
        try:
            response = LLM_WITH_TOOLS.invoke(messages)
        except APIStatusError as error:
            _print_groq_error(error)
            loop_stopped_reason = "LLM request failed; report will use captured evidence only."
            break

        messages.append(response)
        tool_calls = response.tool_calls or []

        if not tool_calls:
            print("Model returned no further tool requests.")
            loop_stopped_reason = "Model stopped requesting tools."
            if isinstance(response.content, str):
                final_text = response.content
            break

        stop_after_batch = False

        for call in tool_calls:
            tool_name = call.get("name", "")
            args = dict(call.get("args") or {})
            call_id = call.get("id") or f"missing-{iteration}-{tool_name}"
            status = "executed"
            tool_output = ""

            print(f"\nRequested tool: {tool_name}")

            if tool_name not in TOOLS_BY_NAME:
                status = "blocked: unknown tool"
                tool_output = f"Tool blocked: '{tool_name}' is not registered."

            elif tool_name == "web_search":
                if search_calls >= MAX_SEARCH_CALLS:
                    status = "blocked: search limit reached"
                    tool_output = "Search limit reached. Continue with captured sources."
                    stop_after_batch = True
                else:
                    search_calls += 1
                    try:
                        requested_results = int(args.get("max_results", MAX_SEARCH_RESULTS))
                    except (TypeError, ValueError):
                        requested_results = MAX_SEARCH_RESULTS
                    args["max_results"] = max(1, min(requested_results, MAX_SEARCH_RESULTS))
                    result = TOOLS_BY_NAME[tool_name].invoke(args)
                    payload = _tool_payload(result)

                    if not payload.get("ok"):
                        status = "failed"
                        tool_output = json.dumps(payload, ensure_ascii=False)
                    else:
                        new_sources = []
                        seen_domains = set()
                        raw_results = payload.get("results", [])

                        # Prefer distinct domains. Keep URL duplicates out.
                        selected_results = []
                        for item in raw_results:
                            raw_url = str(item.get("url") or "")
                            canonical = canonicalize_url(raw_url)
                            if not canonical or canonical in source_by_url:
                                continue
                            domain = _domain(raw_url)
                            if domain in seen_domains:
                                continue
                            seen_domains.add(domain)
                            selected_results.append(item)
                            if len(selected_results) >= MAX_SEARCH_RESULTS:
                                break

                        for item in selected_results:
                            raw_url = str(item.get("url") or "")
                            canonical = canonicalize_url(raw_url)
                            source_id = f"S{len(source_by_url) + 1}"
                            record = {
                                "source_id": source_id,
                                "title": str(item.get("title") or "Untitled source")[:180],
                                "url": raw_url,
                                "canonical_url": canonical,
                                "domain": _domain(raw_url),
                                "snippet": str(item.get("snippet") or "")[:MAX_SNIPPET_CHARS],
                                "search_date_hint": str(item.get("search_date_hint") or ""),
                                "published_date": None,
                                "modified_date": None,
                                "content": "",
                                "read_status": "search result only",
                                "captured_at_utc": current_utc_timestamp(),
                            }
                            source_by_url[canonical] = record
                            new_sources.append(record)

                        tool_output = _compact_search_payload(payload, new_sources)
                        print(f"Search executed. Unique sources captured: {len(new_sources)}")

            elif tool_name == "web_reader":
                requested_url = str(args.get("url") or "").strip()
                canonical = canonicalize_url(requested_url)
                source = source_by_url.get(canonical)

                if not canonical or source is None:
                    status = "blocked: URL was not returned by web_search"
                    tool_output = (
                        "Webpage read blocked. Select a URL exactly from the "
                        "previous web_search results."
                    )
                elif canonical in attempted_urls:
                    status = "blocked: duplicate URL"
                    tool_output = "This URL was already attempted. Choose another source."
                elif source["domain"] in read_domains:
                    status = "blocked: duplicate source domain"
                    tool_output = (
                        "A page from this domain was already read. Choose a "
                        "different source domain to improve source diversity."
                    )
                elif pages_read >= MAX_PAGES_TO_READ:
                    status = "blocked: page limit reached"
                    tool_output = "Page-read limit reached. Prepare the report from collected evidence."
                    stop_after_batch = True
                else:
                    attempted_urls.add(canonical)
                    pages_read += 1
                    read_domains.add(source["domain"])
                    print(f"Executing web_reader ({pages_read}/{MAX_PAGES_TO_READ} pages)")

                    result = TOOLS_BY_NAME[tool_name].invoke({"url": requested_url})
                    payload = _tool_payload(result)

                    if not payload.get("ok"):
                        source["read_status"] = "read failed"
                        source["read_error"] = str(payload.get("error") or "Unknown webpage error")
                        status = "failed"
                        tool_output = json.dumps(
                            {
                                "source_id": source["source_id"],
                                "ok": False,
                                "error": source["read_error"],
                            },
                            ensure_ascii=False,
                        )
                    else:
                        final_url = str(payload.get("url") or requested_url)
                        source["url"] = final_url
                        source["canonical_url"] = canonicalize_url(final_url) or canonical
                        source["domain"] = _domain(final_url)
                        read_domains.add(source["domain"])
                        source["title"] = str(payload.get("title") or source["title"])
                        source["published_date"] = payload.get("published_date")
                        source["modified_date"] = payload.get("modified_date")
                        source["content"] = str(payload.get("content") or "")[:MAX_PAGE_TEXT_CHARS]
                        source["read_status"] = "read"
                        source["extracted_at_utc"] = payload.get("extracted_at_utc")
                        source["content_truncated"] = bool(payload.get("content_truncated"))
                        tool_output = _compact_reader_payload(source)
                        print(
                            f"Webpage read completed: {source['source_id']} "
                            f"({len(source['content'])} characters)"
                        )

            else:
                status = "blocked: unsupported tool"
                tool_output = f"Tool '{tool_name}' is not enabled in this research runner."

            print(f"Tool status: {status}")
            messages.append(
                ToolMessage(
                    content=tool_output,
                    tool_call_id=call_id,
                )
            )

            if stop_after_batch:
                break

        # If we've collected the permitted number of pages, do not spend
        # another LLM call asking whether it wants to read a third page.
        if pages_read >= MAX_PAGES_TO_READ:
            loop_stopped_reason = "Maximum webpage-reading limit reached."
            break
        if stop_after_batch:
            loop_stopped_reason = "A tool-call limit was reached."
            break

    else:
        loop_stopped_reason = "Maximum agent iterations reached."

    sources = list(source_by_url.values())
    print("\nPreparing final report from captured source evidence...")

    try:
        report = _make_final_report(topic, sources)
    except APIStatusError as error:
        _print_groq_error(error)
        report = (
            "The LLM could not synthesize the final report because the provider "
            "request failed. Review the source register below and retry with "
            "smaller page limits."
        )

    print("\n========== RESEARCH REPORT ==========")
    print(report)

    citation_check = check_report_citations(
        report,
        {source["source_id"] for source in sources},
    )
    date_warnings = check_report_dates(report, sources, TODAY)

    print(build_source_register(sources, TODAY))

    print("\n========== QUALITY CHECK ==========")
    print(f"Citation markers found: {citation_check['has_citations']}")
    print(f"Known source IDs cited: {citation_check['used_ids'] or 'None'}")
    print(f"Unknown source IDs: {citation_check['unknown_ids'] or 'None'}")
    print(f"Captured sources not cited: {citation_check['unused_ids'] or 'None'}")

    if date_warnings:
        print("Date claims needing manual verification:")
        for warning in date_warnings:
            print(f" - {warning}")
    else:
        print("No unsupported date strings detected by the text-based date check.")

    print(
        "NOTE: Citation-ID and date checks are structural checks. They do not "
        "prove that every factual claim is fully supported by the cited page. "
        "A human review is still required for high-impact research."
    )

    print("\n========== RUN SUMMARY ==========")
    print(f"Search calls: {search_calls}/{MAX_SEARCH_CALLS}")
    print(f"Webpages read: {pages_read}/{MAX_PAGES_TO_READ}")
    print(f"Distinct domains read: {len(read_domains)}")
    print(f"Agent iteration limit: {MAX_ITERATIONS}")
    print(f"Loop stop reason: {loop_stopped_reason or 'Model completed tool use'}")


def main() -> None:
    if len(sys.argv) > 1:
        topic = " ".join(sys.argv[1:]).strip()
    else:
        topic = input("Enter a research topic: ").strip()

    if not topic:
        topic = "Latest developments in LangGraph"
        print(f"No topic entered. Using default: {topic}")

    run_research(topic)


if __name__ == "__main__":
    main()
