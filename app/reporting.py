"""Final report generation and citation-ID validation nodes."""

import re

from langchain_core.messages import SystemMessage, HumanMessage

from app.llm.llm import invoke_llm


def _response_to_text(response) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content
    return str(content)


def finalize_node(state: dict):
    print("\n[FINALIZE] Generating report from verified evidence...")

    evidence_items = state.get("evidence_items", [])
    if not evidence_items:
        report = (
            "Research report was not generated because no findings passed "
            "the exact-quote and claim-support checks. "
            + (state.get("evidence_assessment_error") or "")
        )
        return {"final_report": report}

    evidence_text = "\n\n".join(
        f"""
SOURCE ID: {item['source_id']}
TITLE: {item['title']}
URL: {item['url']}
PUBLISHED DATE: {item.get('published_date') or 'Not found'}
SOURCE QUALITY: {item.get('quality_tier', 'unknown')} ({item.get('quality_score', 'n/a')}/100; heuristic)

ASSESSED CLAIM:
{item['claim']}

EXACT SOURCE QUOTE:
{item['evidence_quote']}

CLAIM VERIFICATION:
{item.get('verification_reason', 'Supported by verifier')}
"""
        for item in evidence_items
    )

    coverage_text = "\n".join(
        f"- {item['aspect']}: {item['status']} "
        f"(sources: {', '.join(item['supporting_source_ids']) or 'none'}). "
        f"{item.get('reason', '')}"
        for item in state.get("coverage_items", [])
    ) or "Coverage assessment was not available."

    date_scope_desc = (state.get("date_scope") or {}).get(
        "description", "No strict publication-date filter was requested."
    )

    try:
        response = invoke_llm([
            SystemMessage(content="""
You are a careful research report writer.
Use only the verified findings and exact quotes supplied.
Do not add outside facts, statistics, dates, or examples.
Do not create claims beyond the assessed findings.
Every factual claim must cite its source ID in exact ASCII square-bracket format, e.g. [S1] or [S2], both in prose and in table cells (do not write bare S1 or full-width brackets like 【S1】).
Use only source IDs supplied in the evidence.
Include source URLs, publication dates, and heuristic quality tiers.
Explain which requested topics are covered, partly covered, or not covered.
Do not present heuristic quality scores as factual reputation rankings.
State limitations clearly.
"""),
            HumanMessage(content=f"""
Research topic:
{state['topic']}

Date filter:
{date_scope_desc}

Verified findings:
{evidence_text}

Research-topic coverage:
{coverage_text}

Write:
1. Executive summary
2. Key findings grouped by topic
3. Topic coverage table
4. Challenges and limitations
5. Conclusion
6. Sources with IDs, URLs, publication dates, and quality tiers

Do not fill missing coverage areas with outside knowledge.
"""),
        ], label="Report generation")
    except Exception as error:
        message = f"Report generation failed: {type(error).__name__}: {error}"
        print("[FINALIZE] ERROR:", message)
        return {"final_report": message}

    report_text = _normalize_citation_brackets(_response_to_text(response))
    return {"final_report": report_text}


def _normalize_citation_brackets(report: str) -> str:
    """Convert full-width citation brackets (e.g., 【S1】, ［S1］) to ASCII [S1]."""
    text = report or ""
    text = re.sub(r"[\u3010\uff3b]\s*(S\d+(?:\s*[,;]\s*S\d+)*)\s*[\u3011\uff3d]", r"[\1]", text)
    return text


def _citation_ids(report: str) -> set[str]:
    """Extract citation IDs from both single ([S1]) and combined ([S1, S2]) markers."""
    normalized = _normalize_citation_brackets(report)
    ids: set[str] = set()
    for group in re.findall(r"\[(S\d+(?:\s*[,;]\s*S\d+)*)\]", normalized):
        ids.update(re.findall(r"S\d+", group))
    return ids


def validate_citations_node(state: dict):
    print("\n[CITATIONS] Validating report citations...")

    report = state.get("final_report", "")
    evidence_items = state.get("evidence_items", [])

    if not evidence_items:
        return {
            "citation_validation_status": "not_run_no_evidence",
            "citation_issues": ["No verified evidence was available."],
        }

    allowed_ids = {
        item["source_id"] for item in evidence_items if item.get("source_id")
    }
    eligible_read_ids = {
        source["source_id"]
        for source in state.get("sources", [])
        if source.get("status") == "read"
        and source.get("research_eligible") is True
    }
    allowed_ids &= eligible_read_ids

    cited_ids = _citation_ids(report)
    invalid_ids = sorted(cited_ids - allowed_ids)
    issues = []

    if invalid_ids:
        issues.append(
            "Report cites source IDs without eligible verified evidence: "
            + ", ".join(invalid_ids)
        )
    if not cited_ids:
        issues.append("Report has no citations in [S1] format.")

    if issues:
        print("[CITATIONS] FAIL:", "; ".join(issues))
        return {
            "citation_validation_status": "failed",
            "citation_issues": issues,
            "final_report": (
                "REPORT WITHHELD: citation ID validation failed.\n"
                + "\n".join(f"- {issue}" for issue in issues)
                + "\n\nOriginal draft:\n"
                + report
            ),
        }

    print("[CITATIONS] PASS: cited IDs have eligible, assessed evidence.")
    return {
        "citation_validation_status": "passed",
        "citation_issues": [],
    }
