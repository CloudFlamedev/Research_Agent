"""Premium dark-theme Streamlit dashboard for the AI Research Agent.

Run from the project root with:
    streamlit run streamlit_app.py
"""

from __future__ import annotations

import html
import time
from typing import Any

import streamlit as st

from app.graph import run_research_with_results
from ui.components import (
    LOGO_SVG,
    PIPELINE_STAGES,
    diagnose_run_issues,
    render_evidence_assessment,
    render_final_report,
    render_overview_metrics,
    render_page_header,
    render_source_register,
    render_stage_tracker,
    render_topic_coverage,
    sanitize_error_text,
)
from ui.styles import inject_styles


EXAMPLE_TOPICS = [
    "Latest developments in Agentic AI",
    "Multi-agent architectures",
    "RAG vs Agentic RAG",
    "AI agent frameworks",
    "Enterprise GenAI applications",
]

NAV_LABELS = {
    "New Research": "◈  New Research",
    "Research Results": "◫  Research Results",
    "About": "◎  About",
}

STAGE_KEYS = [key for key, _, _ in PIPELINE_STAGES]
STAGE_INDEX = {key: idx for idx, key in enumerate(STAGE_KEYS)}
STAGE_LABELS = {key: label for key, label, _ in PIPELINE_STAGES}


def _init_session_state() -> None:
    """Initialize persistent Streamlit session state keys once."""
    defaults: dict[str, Any] = {
        "nav_page": "New Research",
        "topic_input": "",
        "active_topic": "",
        "research_result": None,
        "research_error": "",
        "research_elapsed_seconds": None,
        "is_running": False,
        "stage_states": {},
        "stage_notes": {},
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _clear_results_for_new_research() -> None:
    """Reset the previous research run while preserving a fresh workspace."""
    st.session_state["research_result"] = None
    st.session_state["research_error"] = ""
    st.session_state["research_elapsed_seconds"] = None
    st.session_state["active_topic"] = ""
    st.session_state["topic_input"] = ""
    st.session_state["stage_states"] = {}
    st.session_state["stage_notes"] = {}
    st.session_state["nav_page"] = "New Research"


def _set_example_topic(topic: str) -> None:
    st.session_state["topic_input"] = topic


def _go_to_page(page: str) -> None:
    st.session_state["nav_page"] = page


def _summarize_stage_output(node_name: str, node_output: dict[str, Any]) -> tuple[str, str]:
    """Return (status_tag, human_note) derived strictly from real node output."""
    if node_name == "search_sources":
        count = len(node_output.get("sources") or [])
        if count == 0:
            return "warning", "No sources returned by search backends"
        return "done", f"Discovered {count} unique source(s)"

    if node_name == "read_sources":
        attempts = int(node_output.get("read_attempts") or 0)
        extracted = int(node_output.get("successful_reads") or 0)
        eligible = int(node_output.get("eligible_sources") or 0)
        tag = "done" if eligible > 0 else "warning"
        return tag, f"{attempts} attempt(s), {extracted} extracted, {eligible} date-eligible"

    if node_name == "assess_evidence":
        accepted = len(node_output.get("evidence_items") or [])
        rejected = len(node_output.get("rejected_evidence_items") or [])
        error = node_output.get("evidence_assessment_error") or ""
        if error and accepted == 0:
            return "error", "Evidence assessment produced no verified findings"
        return "done", f"{accepted} accepted, {rejected} rejected"

    if node_name == "assess_coverage":
        items = len(node_output.get("coverage_items") or [])
        error = node_output.get("coverage_error") or ""
        if error and items == 0:
            return "warning", "Coverage assessment unavailable"
        return "done", f"Assessed {items} research aspect(s)"

    if node_name == "finalize":
        report = str(node_output.get("final_report") or "")
        if report.startswith("Report generation failed:"):
            return "error", "Report generation failed"
        if report.startswith("Research report was not generated"):
            return "warning", "Skipped (no verified evidence)"
        return "done", f"Generated report ({len(report):,} chars)"

    if node_name == "validate_citations":
        status = str(node_output.get("citation_validation_status") or "").lower()
        if status == "passed":
            return "done", "Citation validation passed"
        if status == "failed":
            return "error", "Citation validation failed — report withheld"
        return "warning", "Not run (no verified evidence)"

    return "done", "Completed"


def _render_sidebar() -> str:
    """Render dark navy sidebar with brand, navigation, and live pipeline card."""
    with st.sidebar:
        st.markdown(
            f'<div class="sidebar-brand">'
            f'<div class="sidebar-brand-icon">{LOGO_SVG}</div>'
            f'<div>'
            f'<div class="sidebar-brand-title">AI Research Agent</div>'
            f'<div class="sidebar-brand-sub">LangGraph · Groq · Web Search</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        st.markdown('<div class="sidebar-section-label">Navigation</div>', unsafe_allow_html=True)
        page = st.radio(
            "Navigation",
            options=["New Research", "Research Results", "About"],
            format_func=lambda opt: NAV_LABELS.get(opt, opt),
            key="nav_page",
            label_visibility="collapsed",
        )

        if st.session_state.get("research_result") is not None:
            st.markdown("---")
            st.button(
                "＋ Start New Research",
                width="stretch",
                on_click=_clear_results_for_new_research,
            )
            active_topic = st.session_state.get("active_topic") or ""
            if active_topic:
                preview = active_topic[:82] + ("..." if len(active_topic) > 82 else "")
                st.caption(f"Latest: {preview}")

        # Compact pipeline status card reflecting real node states
        stage_states = st.session_state.get("stage_states") or {}
        dot_map = {
            "pending": "pdot-pending",
            "running": "pdot-running",
            "done": "pdot-done",
            "warning": "pdot-warning",
            "error": "pdot-error",
        }
        text_map = {
            "running": "pipeline-step-active",
            "done": "pipeline-step-done",
            "error": "pipeline-step-error",
        }
        steps_html = []
        for key, label, _ in PIPELINE_STAGES:
            state_name = stage_states.get(key, "pending")
            steps_html.append(
                f'<div class="pipeline-step {text_map.get(state_name, "")}">'
                f'<span class="pdot {dot_map.get(state_name, "pdot-pending")}"></span>'
                f'{html.escape(label)}'
                f'</div>'
            )

        st.markdown(
            '<div class="pipeline-box">'
            '<div class="pipeline-title">Research Pipeline</div>'
            + "".join(steps_html)
            + '</div>',
            unsafe_allow_html=True,
        )

    return page


def _execute_research(topic: str) -> None:
    """Run the existing LangGraph workflow with real streaming node updates."""
    if st.session_state.get("is_running"):
        st.warning("A research run is already in progress.")
        return

    st.session_state["is_running"] = True
    st.session_state["research_error"] = ""
    st.session_state["research_result"] = None
    st.session_state["active_topic"] = topic

    stage_states: dict[str, str] = {key: "pending" for key in STAGE_KEYS}
    stage_notes: dict[str, str] = {}
    stage_states[STAGE_KEYS[0]] = "running"

    progress_bar = st.progress(0.0, text=f"Running {STAGE_LABELS[STAGE_KEYS[0]]}...")
    status_box = st.status("Executing LangGraph research pipeline...", expanded=True)
    with status_box:
        tracker_placeholder = st.empty()
        with tracker_placeholder.container():
            render_stage_tracker(stage_states, stage_notes)

    started = time.monotonic()

    def _on_stage_update(node_name: str, node_output: dict[str, Any], _full_state: dict[str, Any]) -> None:
        tag, note = _summarize_stage_output(node_name, node_output)
        stage_states[node_name] = tag
        stage_notes[node_name] = note

        idx = STAGE_INDEX.get(node_name, -1)
        completed_count = sum(1 for k in STAGE_KEYS if stage_states.get(k) in {"done", "warning", "error"})
        if idx >= 0 and idx + 1 < len(STAGE_KEYS):
            next_key = STAGE_KEYS[idx + 1]
            if stage_states.get(next_key) == "pending":
                stage_states[next_key] = "running"
            progress_bar.progress(
                completed_count / len(STAGE_KEYS),
                text=f"{completed_count}/{len(STAGE_KEYS)} stages finished · Running {STAGE_LABELS[next_key]}...",
            )
        else:
            progress_bar.progress(1.0, text=f"{len(STAGE_KEYS)}/{len(STAGE_KEYS)} stages finished.")

        with tracker_placeholder.container():
            render_stage_tracker(stage_states, stage_notes)

    try:
        final_state = run_research_with_results(topic, on_stage_update=_on_stage_update)
        elapsed = round(time.monotonic() - started, 2)

        st.session_state["research_result"] = final_state
        st.session_state["research_elapsed_seconds"] = elapsed
        st.session_state["stage_states"] = stage_states
        st.session_state["stage_notes"] = stage_notes

        citation_status = str(final_state.get("citation_validation_status") or "").lower()
        if citation_status == "passed":
            status_box.update(
                label=f"Research complete in {elapsed}s — Citation validation passed",
                state="complete",
                expanded=False,
            )
        elif citation_status == "failed":
            status_box.update(
                label=f"Completed in {elapsed}s — Citation validation failed",
                state="error",
                expanded=True,
            )
        else:
            status_box.update(
                label=f"Completed in {elapsed}s with limited or no verified evidence",
                state="complete",
                expanded=True,
            )
        progress_bar.progress(1.0, text=f"Finished in {elapsed} seconds.")

    except Exception as error:
        elapsed = round(time.monotonic() - started, 2)
        safe_msg = sanitize_error_text(f"{type(error).__name__}: {error}")
        st.session_state["research_error"] = safe_msg
        st.session_state["research_elapsed_seconds"] = elapsed
        for key, val in list(stage_states.items()):
            if val == "running":
                stage_states[key] = "error"
                stage_notes[key] = "Interrupted by an unexpected error"
        st.session_state["stage_states"] = stage_states
        st.session_state["stage_notes"] = stage_notes
        with tracker_placeholder.container():
            render_stage_tracker(stage_states, stage_notes)
        status_box.update(label="Research pipeline failed", state="error", expanded=True)
        progress_bar.empty()
        st.error(f"Unexpected backend error: {safe_msg}")
    finally:
        st.session_state["is_running"] = False


def _render_results_sections(result: dict[str, Any]) -> None:
    """Render structured 5-tab results dashboard from real LangGraph state."""
    topic_text = str(result.get("topic") or st.session_state.get("active_topic") or "Research")
    elapsed = st.session_state.get("research_elapsed_seconds")
    subtitle = f"Elapsed: {elapsed}s" if elapsed is not None else "Latest completed research run"

    render_page_header(
        title=html.escape(topic_text),
        subtitle=subtitle,
        eyebrow="Research Results",
    )

    overview_tab, sources_tab, evidence_tab, coverage_tab, report_tab = st.tabs([
        "Research Overview",
        "Sources",
        "Evidence Assessment",
        "Topic Coverage",
        "Final Research Report",
    ])

    with overview_tab:
        render_overview_metrics(result)
        issues = diagnose_run_issues(result)
        if issues:
            st.markdown("")
            for severity, msg in issues:
                if severity == "error":
                    st.error(msg)
                else:
                    st.warning(msg)

        if st.session_state.get("stage_states"):
            st.markdown('<div class="section-heading" style="margin-top:1.1rem;">Pipeline Run Summary</div>', unsafe_allow_html=True)
            render_stage_tracker(
                st.session_state["stage_states"],
                st.session_state.get("stage_notes") or {},
            )

    with sources_tab:
        render_source_register(result)

    with evidence_tab:
        render_evidence_assessment(result)

    with coverage_tab:
        render_topic_coverage(result)

    with report_tab:
        render_final_report(result)


def _render_new_research_page() -> None:
    """Render the main research input page."""
    render_page_header(
        title='AI <span class="hero-title-accent">Research Agent</span>',
        subtitle="Discover. Analyse. Verify. Research with intelligence.",
    )

    st.markdown('<div class="section-heading">Research Topic</div>', unsafe_allow_html=True)
    topic_value = st.text_area(
        "Enter your research topic",
        key="topic_input",
        height=128,
        placeholder="Example: Latest developments in Agentic AI, multi-agent systems, and enterprise applications in 2026.",
        label_visibility="collapsed",
    )

    st.caption("Suggested topics")
    row1 = st.columns(3)
    for col, example in zip(row1, EXAMPLE_TOPICS[:3]):
        with col:
            st.button(
                example,
                key=f"example_{example}",
                width="stretch",
                on_click=_set_example_topic,
                args=(example,),
            )
    row2 = st.columns(3)
    for col, example in zip(row2, EXAMPLE_TOPICS[3:]):
        with col:
            st.button(
                example,
                key=f"example_{example}",
                width="stretch",
                on_click=_set_example_topic,
                args=(example,),
            )

    st.markdown("")
    btn_col, _ = st.columns([1.45, 3.55])
    with btn_col:
        start_clicked = st.button(
            "Start Research",
            type="primary",
            width="stretch",
            disabled=bool(st.session_state.get("is_running")),
        )

    if start_clicked:
        cleaned_topic = (topic_value or "").strip()
        if not cleaned_topic:
            st.warning("Please enter a research topic before starting.")
        else:
            _execute_research(cleaned_topic)

    if st.session_state.get("research_error"):
        st.error(f"Last run failed: {st.session_state['research_error']}")

    if st.session_state.get("research_result") is not None:
        st.markdown("---")
        _render_results_sections(st.session_state["research_result"])


def _render_results_page() -> None:
    """Render the dedicated Research Results navigation page."""
    result = st.session_state.get("research_result")
    if result is None:
        render_page_header(
            title='Research <span class="hero-title-accent">Results</span>',
            subtitle="No research run yet. Enter a topic on New Research to generate verified findings.",
        )
        st.button(
            "Go to New Research",
            type="primary",
            on_click=_go_to_page,
            args=("New Research",),
        )
        return

    _render_results_sections(result)


def _render_about_page() -> None:
    """Render project technology stack and pipeline overview."""
    render_page_header(
        title='About <span class="hero-title-accent">AI Research Agent</span>',
        subtitle="An evidence-grounded research assistant built with Python, LangGraph, Groq, and Streamlit.",
    )

    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.markdown("### Technology Stack")
            st.markdown(
                """
- **Python** — Core application runtime
- **Streamlit** — Interactive dark-theme research dashboard
- **LangGraph** — Stateful multi-node workflow orchestration
- **LangChain** — LLM and tool abstractions
- **Groq** — Fast LLM inference with model fallback
- **DDGS Web Search** — Source discovery across web and news backends
- **Requests** — HTTP fetching for candidate source pages
- **BeautifulSoup** — HTML parsing and metadata/text extraction
"""
            )

    with col2:
        with st.container(border=True):
            st.markdown("### Research Pipeline")
            st.markdown(
                """
1. **Source Discovery** — Searches the web and prioritizes candidate URLs.
2. **Parallel Source Reading** — Extracts page text and checks publication dates.
3. **Evidence Assessment** — Verifies verbatim quotes in Python and confirms claims with a second LLM check.
4. **Topic Coverage Assessment** — Audits which requested aspects are covered, partial, or missing.
5. **Report Generation** — Synthesizes a cited Markdown report strictly from verified findings.
6. **Citation Validation** — Blocks unverified reports before display.
"""
            )

    st.info(
        "Quality scores displayed in the Source Register are transparent domain-based heuristics "
        "used only to prioritize reading order — not factual accuracy or reputation rankings."
    )


def main() -> None:
    st.set_page_config(
        page_title="AI Research Agent",
        page_icon="✦",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_styles()
    _init_session_state()

    page = _render_sidebar()

    if page == "New Research":
        _render_new_research_page()
    elif page == "Research Results":
        _render_results_page()
    else:
        _render_about_page()


if __name__ == "__main__":
    main()
