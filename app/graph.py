"""LangGraph orchestration for the Research Agent.

Each node's implementation is kept in a separate module.
This file defines shared state, connects the nodes, and runs the workflow.
"""

from typing import Any, Callable, TypedDict

from langgraph.graph import StateGraph, START, END

from app.source_discovery import search_sources_node
from app.source_reader import read_sources_node
from app.evidence_assessment import assess_evidence_node
from app.coverage_assessment import assess_coverage_node
from app.reporting import finalize_node, validate_citations_node


class ResearchState(TypedDict):
    topic: str
    date_scope: dict
    sources: list[dict]
    read_attempts: int
    successful_reads: int
    eligible_sources: int
    evidence_items: list[dict]
    rejected_evidence_items: list[dict]
    evidence_assessment_error: str
    coverage_items: list[dict]
    coverage_error: str
    final_report: str
    citation_validation_status: str
    citation_issues: list[str]


# Build the graph
builder = StateGraph(ResearchState)

builder.add_node("search_sources", search_sources_node)
builder.add_node("read_sources", read_sources_node)
builder.add_node("assess_evidence", assess_evidence_node)
builder.add_node("assess_coverage", assess_coverage_node)
builder.add_node("finalize", finalize_node)
builder.add_node("validate_citations", validate_citations_node)

builder.add_edge(START, "search_sources")
builder.add_edge("search_sources", "read_sources")
builder.add_edge("read_sources", "assess_evidence")
builder.add_edge("assess_evidence", "assess_coverage")
builder.add_edge("assess_coverage", "finalize")
builder.add_edge("finalize", "validate_citations")
builder.add_edge("validate_citations", END)

research_graph = builder.compile()


def build_initial_state(topic: str) -> dict:
    """Create the initial LangGraph state for a research topic."""
    return {
        "topic": (topic or "").strip(),
        "date_scope": {},
        "sources": [],
        "read_attempts": 0,
        "successful_reads": 0,
        "eligible_sources": 0,
        "evidence_items": [],
        "rejected_evidence_items": [],
        "evidence_assessment_error": "",
        "coverage_items": [],
        "coverage_error": "",
        "final_report": "",
        "citation_validation_status": "",
        "citation_issues": [],
    }


def run_research_with_results(
    topic: str,
    on_stage_update: Callable[[str, dict[str, Any], dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Run the research graph and return the complete final state.

    When ``on_stage_update`` is supplied, LangGraph node updates are streamed
    and passed to the callback as ``(node_name, node_output, cumulative_state)``.
    """
    initial_state = build_initial_state(topic)

    if on_stage_update is None:
        return research_graph.invoke(initial_state)

    state: dict[str, Any] = dict(initial_state)
    for event in research_graph.stream(initial_state, stream_mode="updates"):
        if not isinstance(event, dict):
            continue
        for node_name, node_output in event.items():
            if isinstance(node_output, dict):
                state.update(node_output)
                on_stage_update(node_name, node_output, dict(state))
            else:
                on_stage_update(node_name, {}, dict(state))

    return state


def run_research(topic: str) -> str:
    result = run_research_with_results(topic)

    print("\n========== SOURCE REGISTER ==========")
    if not result.get("sources"):
        print("No sources were discovered.")

    for source in result.get("sources", []):
        print(f"\nID: {source['source_id']}")
        print(f"Title: {source['title']}")
        print(f"URL: {source['url']}")
        print(f"Read status: {source.get('status')}")
        print(
            f"Source quality: {source.get('quality_score')} "
            f"({source.get('quality_tier')}; heuristic)"
        )
        print(
            f"Date status: {source.get('date_status', 'not checked')} | "
            f"Research eligible: {source.get('research_eligible', False)}"
        )
        if source.get("published_date"):
            print(f"Published date: {source['published_date']}")
        if source.get("read_elapsed_seconds") is not None:
            print(f"Read time: {source['read_elapsed_seconds']} seconds")
        if source.get("read_error"):
            print(f"Read error: {source['read_error']}")
        if source.get("date_reason"):
            print(f"Date note: {source['date_reason']}")

    print("\n=====================================")
    print(
        f"Read attempts: {result.get('read_attempts', 0)} | "
        f"Pages extracted: {result.get('successful_reads', 0)} | "
        f"Date-eligible pages: {result.get('eligible_sources', 0)}"
    )
    print(f"Accepted evidence findings: {len(result.get('evidence_items', []))}")
    print(f"Coverage aspects: {len(result.get('coverage_items', []))}")
    print(f"Citation validation: {result.get('citation_validation_status')}")

    for issue in result.get("citation_issues", []):
        print("[CITATION ISSUE]", issue)

    return result.get("final_report", "")


if __name__ == "__main__":
    topic = input("\nEnter research topic: ").strip()

    if not topic:
        print("Please enter a research topic.")
    else:
        try:
            report = run_research(topic)
            print("\n========== FINAL RESEARCH REPORT ==========\n")
            print(report)
        except Exception as error:
            print(f"\nResearch Agent failed: {type(error).__name__}: {error}")
