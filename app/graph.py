import json
import time
from typing import Any

from langgraph.graph import StateGraph, START, END, MessagesState
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from app.research_quality import safe_json_loads, canonicalize_url
from app.llm.llm import llm
from app.tools.research_tools import web_search
from app.tools.web_reader_tool import web_reader


# =====================================================
# 1. CONFIGURATION
# =====================================================

MAX_SEARCH_RESULTS = 5
MAX_READ_ATTEMPTS = 5
TARGET_SUCCESSFUL_SOURCES = 3
MIN_CONTENT_CHARS = 200

RECURSION_LIMIT = 10

SYSTEM_PROMPT = """
You are an AI Research Agent.

Research the user's topic using the supplied web search and webpage reader.
Use recent and reliable sources where possible.
Do not invent facts, dates, statistics, or citations.
Search snippets are discovery aids. They are not verified evidence.
Only successfully extracted webpage content can be used as evidence.
"""


# =====================================================
# 2. STATE
# =====================================================

class ResearchState(MessagesState):
    topic: str
    sources: list[dict]
    search_calls: int
    read_attempts: int
    successful_reads: int
    final_report: str


# =====================================================
# 3. HELPERS
# =====================================================

def parse_tool_result(raw_result: Any) -> dict:
    """Convert a tool response into a dictionary safely."""
    if isinstance(raw_result, dict):
        return raw_result

    if isinstance(raw_result, str):
        parsed = safe_json_loads(raw_result)
        if isinstance(parsed, dict):
            return parsed

    return {
        "ok": False,
        "error_type": "InvalidToolResponse",
        "error": "Tool returned a response that was not valid JSON.",
    }


def get_source_key(source: dict) -> str:
    return canonicalize_url(
        source.get("canonical_url") or source.get("url") or ""
    )


# =====================================================
# 4. SEARCH NODE
# =====================================================

def search_sources_node(state: ResearchState):
    """Run one search and store up to five unique source URLs."""
    print("\n[SEARCH] Searching the web once...")

    started = time.monotonic()

    try:
        raw_result = web_search.invoke({
            "query": state["topic"],
            "max_results": MAX_SEARCH_RESULTS,
        })
        payload = parse_tool_result(raw_result)
    except Exception as error:
        payload = {
            "ok": False,
            "error_type": type(error).__name__,
            "error": str(error),
            "results": [],
        }

    if payload.get("ok") is False:
        print("[SEARCH] Search failed:")
        print(payload.get("error", "Unknown search error"))

    results = payload.get("results", [])
    sources = []
    seen_urls = set()

    for item in results:
        if not isinstance(item, dict):
            continue

        url = str(item.get("url") or "").strip()
        canonical = canonicalize_url(
            item.get("canonical_url") or url
        )

        if not url or not canonical or canonical in seen_urls:
            continue

        seen_urls.add(canonical)

        sources.append({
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
            "read_error": "",
            "read_elapsed_seconds": None,
        })

        if len(sources) >= MAX_SEARCH_RESULTS:
            break

    elapsed = round(time.monotonic() - started, 2)

    print(f"[SEARCH] Found {len(sources)} unique source(s).")
    print(f"[SEARCH] Search elapsed time: {elapsed} seconds.")

    return {
        "sources": sources,
        "search_calls": 1,
        "read_attempts": 0,
        "successful_reads": 0,
    }


# =====================================================
# 5. CONTROLLED SOURCE READING NODE
# =====================================================

def read_sources_node(state: ResearchState):
    """
    Read sources in search-result order.
    Skip failed sources and continue until:
      - three sources are successfully read, or
      - five reading attempts have been made.
    """
    print("\n[READER] Starting controlled source reading...")

    sources = [dict(source) for source in state.get("sources", [])]
    read_attempts = 0
    successful_reads = 0

    for source in sources:
        if successful_reads >= TARGET_SUCCESSFUL_SOURCES:
            print(
                f"[READER] Target reached: "
                f"{TARGET_SUCCESSFUL_SOURCES} successful sources."
            )
            break

        if read_attempts >= MAX_READ_ATTEMPTS:
            print(
                f"[READER] Read limit reached: "
                f"{MAX_READ_ATTEMPTS} attempts."
            )
            break

        # Only try sources that have not already been attempted.
        if source.get("status") != "discovered":
            continue

        read_attempts += 1
        source["status"] = "reading"

        print(
            f"\n[READER] Attempt {read_attempts}/{MAX_READ_ATTEMPTS}: "
            f"{source.get('source_id')} - {source.get('title')}"
        )
        print(f"[READER] URL: {source.get('url')}")

        started = time.monotonic()

        try:
            raw_result = web_reader.invoke({"url": source["url"]})
            payload = parse_tool_result(raw_result)

            elapsed = round(time.monotonic() - started, 2)
            source["read_elapsed_seconds"] = elapsed

            if payload.get("ok") is True:
                content = str(payload.get("content") or "").strip()

                source["title"] = (
                    payload.get("title") or source.get("title")
                )
                source["url"] = (
                    payload.get("url") or source.get("url")
                )
                source["canonical_url"] = canonicalize_url(source["url"])
                source["published_date"] = payload.get("published_date")
                source["modified_date"] = payload.get("modified_date")
                source["http_status"] = payload.get("http_status")
                source["content"] = content

                if len(content) >= MIN_CONTENT_CHARS:
                    source["status"] = "read"
                    source["read_error"] = ""
                    successful_reads += 1

                    print(
                        f"[READER] SUCCESS: {source['source_id']} "
                        f"({len(content)} characters, {elapsed}s)"
                    )
                else:
                    source["status"] = "empty_content"
                    source["read_error"] = (
                        f"Only {len(content)} characters extracted; "
                        f"minimum is {MIN_CONTENT_CHARS}."
                    )
                    print(
                        f"[READER] SKIPPED: {source['source_id']} - "
                        f"{source['read_error']}"
                    )
            else:
                source["status"] = "read_failed"
                source["http_status"] = payload.get("http_status")
                source["read_error"] = (
                    payload.get("error")
                    or payload.get("error_type")
                    or "Reader returned ok=False."
                )

                print(
                    f"[READER] FAILED: {source['source_id']} - "
                    f"{source['read_error']} ({elapsed}s)"
                )

        except Exception as error:
            elapsed = round(time.monotonic() - started, 2)
            source["status"] = "read_failed"
            source["read_elapsed_seconds"] = elapsed
            source["read_error"] = (
                f"{type(error).__name__}: {str(error)[:400]}"
            )

            print(
                f"[READER] FAILED: {source['source_id']} - "
                f"{source['read_error']} ({elapsed}s)"
            )

    print(
        f"\n[READER] Finished. Attempts: {read_attempts}; "
        f"successful reads: {successful_reads}."
    )

    return {
        "sources": sources,
        "read_attempts": read_attempts,
        "successful_reads": successful_reads,
    }


# =====================================================
# 6. FINAL REPORT NODE
# =====================================================

def finalize_node(state: ResearchState):
    print("\n[FINALIZE] Preparing the research report...")

    verified_sources = [
        source
        for source in state.get("sources", [])
        if source.get("status") == "read"
        and len((source.get("content") or "").strip()) >= MIN_CONTENT_CHARS
    ]

    if not verified_sources:
        report = (
            "Research could not be completed because no sources were "
            "successfully read. Review the source register for the errors. "
            "Try another topic or run the research again later."
        )

        return {
            "messages": [AIMessage(content=report)],
            "final_report": report,
        }

    evidence_parts = []

    for source in verified_sources:
        evidence_parts.append(
            f"""
SOURCE ID: {source.get('source_id')}
TITLE: {source.get('title')}
URL: {source.get('url')}
PUBLISHED DATE: {source.get('published_date') or 'Not found in page metadata'}
MODIFIED DATE: {source.get('modified_date') or 'Not found in page metadata'}

EXTRACTED CONTENT:
{source.get('content')}
"""
        )

    evidence = "\n\n".join(evidence_parts)

    response = llm.invoke([
        SystemMessage(
            content="""
You are a careful research report writer.

Rules:
- Use only the extracted source content supplied by the user message.
- Do not use outside knowledge.
- Do not invent facts, dates, statistics, source titles, or citations.
- Cite claims with the exact source ID, such as [S1].
- Include source URLs and publication dates when available.
- Do not claim that a source supports a statement unless its extracted content supports it.
- Clearly state when the available sources do not answer part of the research topic.
- Separate confirmed findings from limitations.
"""
        ),
        HumanMessage(
            content=f"""
Research topic:
{state.get('topic')}

Number of successfully read sources:
{len(verified_sources)}

Extracted source evidence:
{evidence}

Write a structured research report with:
1. Executive summary
2. Key findings grouped by topic
3. Challenges and limitations
4. Conclusion
5. Sources with IDs, URLs, and publication dates

Do not cite sources that are not included in the extracted evidence.
"""
        ),
    ])

    report = response.content
    if not isinstance(report, str):
        report = str(report)

    return {
        "messages": [AIMessage(content=report)],
        "final_report": report,
    }


# =====================================================
# 7. BUILD LANGGRAPH
# =====================================================

builder = StateGraph(ResearchState)

builder.add_node("search_sources", search_sources_node)
builder.add_node("read_sources", read_sources_node)
builder.add_node("finalize", finalize_node)

builder.add_edge(START, "search_sources")
builder.add_edge("search_sources", "read_sources")
builder.add_edge("read_sources", "finalize")
builder.add_edge("finalize", END)

research_graph = builder.compile()


# =====================================================
# 8. RUN RESEARCH
# =====================================================

def run_research(topic: str):
    initial_state = {
        "messages": [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=f"Research this topic: {topic}"),
        ],
        "topic": topic,
        "sources": [],
        "search_calls": 0,
        "read_attempts": 0,
        "successful_reads": 0,
        "final_report": "",
    }

    result = research_graph.invoke(
        initial_state,
        config={"recursion_limit": RECURSION_LIMIT},
    )

    print("\n========== SOURCE REGISTER ==========")

    if not result.get("sources"):
        print("No sources were discovered.")

    for source in result.get("sources", []):
        print(f"\nID: {source.get('source_id')}")
        print(f"Title: {source.get('title')}")
        print(f"URL: {source.get('url')}")
        print(f"Status: {source.get('status')}")

        if source.get("published_date"):
            print(f"Published date: {source.get('published_date')}")

        if source.get("read_elapsed_seconds") is not None:
            print(
                "Read time:",
                source.get("read_elapsed_seconds"),
                "seconds",
            )

        if source.get("read_error"):
            print("Read error:", source.get("read_error"))

    print("\n=====================================")
    print(
        f"Search calls: {result.get('search_calls', 0)} | "
        f"Read attempts: {result.get('read_attempts', 0)} | "
        f"Successful reads: {result.get('successful_reads', 0)}"
    )

    return result.get("final_report") or result["messages"][-1].content


# =====================================================
# 9. APPLICATION ENTRY POINT
# =====================================================

if __name__ == "__main__":
    topic = input("\nEnter research topic: ").strip()

    if not topic:
        print("Please enter a valid research topic.")
    else:
        try:
            report = run_research(topic)

            print("\n================================")
            print("FINAL RESEARCH REPORT")
            print("================================\n")
            print(report)

        except Exception as error:
            print("\nResearch Agent failed.")
            print(f"{type(error).__name__}: {error}")
