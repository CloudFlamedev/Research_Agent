"""Reusable dark-theme rendering and formatting helpers for Streamlit.

All functions read strictly from the real LangGraph state dictionary returned by
``app.graph.run_research_with_results``. No backend modules import Streamlit.
"""

from __future__ import annotations

import csv
import html
import io
import re
from typing import Any
from urllib.parse import urlparse

import streamlit as st


PIPELINE_STAGES: list[tuple[str, str, str]] = [
    ("search_sources", "Source Discovery", "Search the web and rank candidate URLs"),
    ("read_sources", "Parallel Source Reading", "Fetch HTML pages and check publication dates"),
    ("assess_evidence", "Evidence Assessment", "Extract verbatim quotes and verify claims"),
    ("assess_coverage", "Topic Coverage Assessment", "Audit requested research aspects"),
    ("finalize", "Report Generation", "Synthesize a cited Markdown report"),
    ("validate_citations", "Citation Validation", "Verify cited IDs match eligible evidence"),
]

LOGO_SVG = (
    '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" '
    'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<path d="M12 2L14.8 8.2L21 11L14.8 13.8L12 20L9.2 13.8L3 11L9.2 8.2L12 2Z" '
    'stroke="white" stroke-width="1.9" stroke-linejoin="round"/>'
    '<circle cx="19" cy="5" r="1.6" fill="white"/>'
    '</svg>'
)


def sanitize_error_text(text: str) -> str:
    """Strip secret-like tokens (e.g., Groq API keys) before showing errors."""
    cleaned = str(text or "")
    cleaned = re.sub(r"gsk_[A-Za-z0-9_-]+", "[REDACTED_KEY]", cleaned)
    cleaned = re.sub(r"Bearer\s+[A-Za-z0-9._-]+", "Bearer [REDACTED]", cleaned, flags=re.I)
    return cleaned


def _safe_http_url(url: Any) -> str:
    text = str(url or "").strip()
    if text.lower().startswith(("http://", "https://")):
        return text
    return ""


def _domain_from_url(url: Any) -> str:
    safe = _safe_http_url(url)
    if not safe:
        return "Unknown"
    host = (urlparse(safe).hostname or "").lower()
    return host.removeprefix("www.") or "Unknown"


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""))


def _read_status_badge(source: dict[str, Any]) -> tuple[str, str]:
    """Return (label, css_class) for read status."""
    raw = str(source.get("status") or "discovered").lower()
    if raw == "read":
        return "READ", "badge-green"
    if raw == "read_failed":
        return "READ_FAILED", "badge-red"
    if raw == "empty_content":
        return "EMPTY_CONTENT", "badge-red"
    return "DISCOVERED", "badge-slate"


def _date_eligibility_badge(source: dict[str, Any]) -> tuple[str, str]:
    """Return (label, css_class) for publication-date eligibility."""
    raw = str(source.get("date_status") or "").lower()
    if raw == "date_eligible":
        return "DATE_ELIGIBLE", "badge-green"
    if raw == "date_unknown":
        return "DATE_UNKNOWN", "badge-yellow"
    if raw in {"out_of_date_range", "future_date"}:
        return raw.upper(), "badge-orange"
    if source.get("research_eligible") is True:
        return "ELIGIBLE", "badge-green"
    return "NOT_CHECKED", "badge-slate"


def _citation_status_display(status: str) -> tuple[str, str]:
    """Return (label, css_class) for citation validation status."""
    norm = str(status or "").strip().lower()
    if norm == "passed":
        return "Passed", "val-ok"
    if norm == "failed":
        return "Failed", "val-fail"
    if norm == "not_run_no_evidence":
        return "Not Run", "val-warn"
    return "Pending", "val-cyan"


def linkify_citations(report_markdown: str, sources: list[dict[str, Any]]) -> str:
    """Turn inline [S1] or [S1, S2] citations into clickable Markdown links.

    Leaves already-linked ``[S1](...)`` markers untouched and only links IDs
    that have a valid public HTTP(S) URL in the real source register.
    """
    if not report_markdown:
        return ""

    url_map = {
        str(src.get("source_id") or ""): _safe_http_url(src.get("url"))
        for src in sources
        if src.get("source_id") and _safe_http_url(src.get("url"))
    }
    if not url_map:
        return report_markdown

    def _replace_group(match: re.Match[str]) -> str:
        inner = match.group(1)
        tokens = [tok.strip() for tok in re.split(r"[,;]", inner) if tok.strip()]
        linked = [
            f"[[{tok}]({url_map[tok]})]" if tok in url_map else f"[{tok}]"
            for tok in tokens
        ]
        return " ".join(linked)

    return re.sub(
        r"\[(S\d+(?:\s*[,;]\s*S\d+)*)\](?!\()",
        _replace_group,
        report_markdown,
    )


def report_markdown_to_plain_text(report_markdown: str) -> str:
    """Convert Markdown report to clean, readable plain text for .txt export."""
    text = str(report_markdown or "")
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1 (\2)", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return text.strip()


def build_source_register_csv(sources: list[dict[str, Any]]) -> str:
    """Serialize the real source register to UTF-8 CSV."""
    buffer = io.StringIO()
    fieldnames = [
        "source_id",
        "title",
        "url",
        "published_date",
        "quality_score",
        "quality_tier",
        "status",
        "date_status",
        "research_eligible",
        "http_status",
        "read_elapsed_seconds",
        "read_error",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    for src in sources:
        writer.writerow({key: src.get(key, "") for key in fieldnames})
    return buffer.getvalue()


def diagnose_run_issues(state: dict[str, Any]) -> list[tuple[str, str]]:
    """Inspect real graph state and return (severity, message) user diagnostics."""
    issues: list[tuple[str, str]] = []
    sources = state.get("sources") or []
    read_attempts = int(state.get("read_attempts") or 0)
    successful_reads = int(state.get("successful_reads") or 0)
    eligible_sources = int(state.get("eligible_sources") or 0)
    evidence_error = sanitize_error_text(state.get("evidence_assessment_error") or "")
    coverage_error = sanitize_error_text(state.get("coverage_error") or "")
    citation_status = str(state.get("citation_validation_status") or "").lower()
    citation_issues = state.get("citation_issues") or []
    final_report = str(state.get("final_report") or "")

    if not sources:
        issues.append((
            "error",
            "No sources were discovered. The search backend may have timed out, "
            "been rate-limited, or returned no results. Try rephrasing your query or retrying.",
        ))
        return issues

    forbidden_count = sum(
        1 for s in sources
        if "403" in str(s.get("read_error") or "")
        or s.get("http_status") == 403
    )
    empty_count = sum(1 for s in sources if s.get("status") == "empty_content")

    if read_attempts > 0 and successful_reads == 0:
        issues.append((
            "error",
            f"All {read_attempts} page-reading attempt(s) failed. No HTML content could be extracted.",
        ))
    if forbidden_count:
        issues.append((
            "warning",
            f"{forbidden_count} source(s) blocked access with HTTP 403 Forbidden.",
        ))
    if empty_count:
        issues.append((
            "warning",
            f"{empty_count} source(s) returned insufficient or empty webpage content.",
        ))
    if successful_reads > 0 and eligible_sources == 0:
        issues.append((
            "warning",
            "Pages were extracted, but none passed the publication-date filter for this topic.",
        ))
    if evidence_error:
        severity = "error" if not (state.get("evidence_items") or []) else "warning"
        issues.append((severity, f"Evidence assessment: {evidence_error}"))
    if coverage_error:
        issues.append(("warning", f"Coverage assessment: {coverage_error}"))
    if citation_status == "failed":
        detail = "; ".join(sanitize_error_text(item) for item in citation_issues)
        issues.append((
            "error",
            f"Citation validation FAILED — the report is withheld as unverified. {detail}".strip(),
        ))
    elif final_report.startswith("Report generation failed:"):
        issues.append(("error", sanitize_error_text(final_report)))

    return issues


def render_page_header(title: str, subtitle: str, eyebrow: str = "") -> None:
    """Render the sleek dark top header with AI icon and violet/cyan accent."""
    eyebrow_html = f'<div class="eyebrow">{_esc(eyebrow)}</div>' if eyebrow else ""
    st.markdown(
        f'<div class="hero-card">'
        f'<div class="hero-row">'
        f'<div class="hero-logo">{LOGO_SVG}</div>'
        f'<div>'
        f'{eyebrow_html}'
        f'<h1 class="hero-title">{title}</h1>'
        f'<p class="hero-subtitle">{_esc(subtitle)}</p>'
        f'</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_stage_tracker(stage_states: dict[str, str], stage_notes: dict[str, str] | None = None) -> None:
    """Render the vertical 6-stage pipeline stepper from live LangGraph events."""
    stage_notes = stage_notes or {}
    row_class_map = {
        "running": "stage-row stage-row-active",
        "done": "stage-row stage-row-done",
        "warning": "stage-row stage-row-warn",
        "error": "stage-row stage-row-error",
    }
    badge_map = {
        "pending": ("PENDING", "badge-slate"),
        "running": ("RUNNING", "badge-cyan"),
        "done": ("DONE", "badge-green"),
        "warning": ("WARNING", "badge-yellow"),
        "error": ("FAILED", "badge-red"),
    }

    parts = ['<div class="stepper">']
    for key, label, desc in PIPELINE_STAGES:
        state_name = stage_states.get(key, "pending")
        row_cls = row_class_map.get(state_name, "stage-row")
        badge_label, badge_cls = badge_map.get(state_name, ("PENDING", "badge-slate"))
        note = stage_notes.get(key) or desc
        parts.append(
            f'<div class="{row_cls}">'
            f'<div class="stage-left">'
            f'<span class="stage-dot stage-dot-{_esc(state_name)}"></span>'
            f'<div>'
            f'<div class="stage-name">{_esc(label)}</div>'
            f'<div class="stage-desc">{_esc(note)}</div>'
            f'</div>'
            f'</div>'
            f'<span class="badge {badge_cls}">{_esc(badge_label)}</span>'
            f'</div>'
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_overview_metrics(state: dict[str, Any]) -> None:
    """Render the 6 research overview cards in a responsive 3×2 grid."""
    sources = state.get("sources") or []
    read_attempts = int(state.get("read_attempts") or 0)
    successful_reads = int(state.get("successful_reads") or 0)
    eligible_sources = int(state.get("eligible_sources") or 0)
    accepted = state.get("evidence_items") or []
    rejected = state.get("rejected_evidence_items") or []
    coverage_items = state.get("coverage_items") or []
    covered_count = sum(1 for c in coverage_items if str(c.get("status") or "").lower() == "covered")
    citation_label, citation_cls = _citation_status_display(
        str(state.get("citation_validation_status") or "")
    )

    coverage_value = f"{covered_count}/{len(coverage_items)}" if coverage_items else "—"
    coverage_sub = "aspects fully covered" if coverage_items else "no coverage data"

    cards = [
        ("Sources Discovered", str(len(sources)), "◈", "val-cyan", "unique URLs found"),
        ("Pages Read", str(successful_reads), "◫", "", f"of {read_attempts} attempt(s)"),
        ("Date-Eligible Sources", str(eligible_sources), "◷", "val-violet", "passed date filter"),
        ("Accepted Findings", str(len(accepted)), "✓", "val-ok" if accepted else "val-warn", f"{len(rejected)} rejected"),
        ("Topic Coverage", coverage_value, "◎", "val-cyan" if coverage_items else "", coverage_sub),
        ("Citation Validation", citation_label, "✦", citation_cls, "source-ID check"),
    ]

    for row_start in (0, 3):
        cols = st.columns(3)
        for col, (label, value, icon, val_cls, sub) in zip(cols, cards[row_start:row_start + 3]):
            with col:
                st.markdown(
                    f'<div class="metric-card">'
                    f'<div class="metric-top">'
                    f'<span class="metric-label">{_esc(label)}</span>'
                    f'<span class="metric-icon">{_esc(icon)}</span>'
                    f'</div>'
                    f'<div class="metric-value {val_cls}">{_esc(value)}</div>'
                    f'<div class="metric-sub">{_esc(sub)}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )


def render_source_register(state: dict[str, Any]) -> None:
    """Render the dark HTML Source Register table and expandable details."""
    sources = state.get("sources") or []
    st.markdown('<div class="section-heading">Source Register</div>', unsafe_allow_html=True)

    date_scope = state.get("date_scope") or {}
    if date_scope.get("description"):
        st.caption(f"Date filter applied: {date_scope['description']}")

    if not sources:
        st.info("No sources were discovered for this research run.")
        return

    rows_html = []
    for src in sources:
        sid = _esc(src.get("source_id", "S?"))
        title = _esc(src.get("title") or "Untitled source")
        url = _safe_http_url(src.get("url"))
        domain = _esc(_domain_from_url(url))
        title_cell = (
            f'<a href="{_esc(url)}" target="_blank" rel="noopener noreferrer">{title}</a>'
            if url
            else title
        )
        pub_date = _esc(src.get("published_date") or "Unknown")
        score = src.get("quality_score")
        tier = str(src.get("quality_tier") or "unknown")
        score_cell = (
            f'<span class="badge badge-violet">{_esc(score)}/100</span>'
            f'<span class="table-muted">{_esc(tier)}</span>'
            if score is not None
            else '<span class="table-muted">N/A</span>'
        )
        read_label, read_cls = _read_status_badge(src)
        date_label, date_cls = _date_eligibility_badge(src)

        rows_html.append(
            "<tr>"
            f'<td><strong>{sid}</strong></td>'
            f'<td style="min-width:220px;">{title_cell}</td>'
            f'<td><span class="table-muted">{domain}</span></td>'
            f'<td style="white-space:nowrap;">{pub_date}</td>'
            f'<td style="white-space:nowrap;">{score_cell}</td>'
            f'<td><span class="badge {read_cls}">{_esc(read_label)}</span></td>'
            f'<td><span class="badge {date_cls}">{_esc(date_label)}</span></td>'
            "</tr>"
        )

    st.markdown(
        '<div class="dark-table-wrap">'
        '<table class="dark-table">'
        '<thead><tr>'
        '<th>Source ID</th>'
        '<th>Article Title</th>'
        '<th>Publisher</th>'
        '<th>Published</th>'
        '<th>Quality</th>'
        '<th>Read Status</th>'
        '<th>Date Eligibility</th>'
        '</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        '</table>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Quality scores are transparent domain-based heuristics used for reading prioritization — "
        "not factual reputation rankings."
    )

    st.markdown('<div class="section-heading" style="margin-top:1.1rem;">Source Details</div>', unsafe_allow_html=True)
    for src in sources:
        sid = src.get("source_id", "S?")
        title = src.get("title") or "Untitled source"
        read_label, read_cls = _read_status_badge(src)
        date_label, date_cls = _date_eligibility_badge(src)
        with st.expander(f"[{sid}] {title}"):
            url = _safe_http_url(src.get("url"))
            st.markdown(
                f'<span class="badge {read_cls}">{_esc(read_label)}</span>'
                f'<span class="badge {date_cls}">{_esc(date_label)}</span>'
                f'<span class="badge badge-violet">Quality: {_esc(src.get("quality_score", "N/A"))}/100 ({_esc(src.get("quality_tier", "unknown"))})</span>',
                unsafe_allow_html=True,
            )
            if url:
                st.markdown(f"**URL:** [{url}]({url})")
            c1, c2, c3 = st.columns(3)
            c1.markdown(f"**Published:** {src.get('published_date') or 'Not found'}")
            c2.markdown(f"**HTTP Status:** {src.get('http_status') or 'N/A'}")
            elapsed = src.get("read_elapsed_seconds")
            c3.markdown(f"**Read Time:** {f'{elapsed}s' if elapsed is not None else 'N/A'}")

            if src.get("date_reason"):
                st.markdown(f"**Date note:** {src['date_reason']}")
            if src.get("read_error"):
                st.error(f"Read error: {sanitize_error_text(src['read_error'])}")
            if src.get("quality_reasons"):
                st.markdown("**Quality-score explanation:** " + " · ".join(src["quality_reasons"]))
            if src.get("snippet"):
                st.markdown(f"**Search snippet:** {src['snippet']}")
            if src.get("content"):
                st.caption("Extracted content preview:")
                content_str = str(src["content"])
                st.text(content_str[:1800] + ("..." if len(content_str) > 1800 else ""))


def render_evidence_assessment(state: dict[str, Any]) -> None:
    """Render accepted and rejected evidence cards with violet quote accents."""
    st.markdown('<div class="section-heading">Evidence Assessment</div>', unsafe_allow_html=True)
    accepted = state.get("evidence_items") or []
    rejected = state.get("rejected_evidence_items") or []
    error_note = sanitize_error_text(state.get("evidence_assessment_error") or "")

    if error_note:
        if accepted:
            st.warning(error_note)
        else:
            st.error(error_note)

    acc_tab, rej_tab = st.tabs([
        f"Accepted Findings ({len(accepted)})",
        f"Rejected Findings ({len(rejected)})",
    ])

    with acc_tab:
        if not accepted:
            st.info("No findings passed both exact-quote matching and claim-support verification.")
        for item in accepted:
            sid = item.get("source_id", "S?")
            url = _safe_http_url(item.get("url"))
            title = item.get("title") or sid
            source_link = (
                f'<a href="{_esc(url)}" target="_blank" rel="noopener noreferrer">{_esc(title)}</a>'
                if url
                else _esc(title)
            )
            quality_score = item.get("quality_score")
            quality_tier = item.get("quality_tier") or "unknown"
            quality_badge = (
                f'<span class="badge badge-violet">Quality {_esc(quality_score)}/100 ({_esc(quality_tier)})</span>'
                if quality_score is not None
                else ""
            )
            pub_date = item.get("published_date") or "Date unknown"
            st.markdown(
                f'<div class="evidence-card">'
                f'<div>'
                f'<span class="badge badge-green">SUPPORTED</span>'
                f'<span class="badge badge-cyan">[{_esc(sid)}]</span>'
                f'{quality_badge}'
                f'<span class="badge badge-slate">{_esc(pub_date)}</span>'
                f'</div>'
                f'<div class="evidence-claim">{_esc(item.get("claim", ""))}</div>'
                f'<div class="evidence-quote">“{_esc(item.get("evidence_quote", ""))}”</div>'
                f'<div class="evidence-meta">'
                f'<strong>Source:</strong> {source_link}<br>'
                f'<strong>Verification:</strong> {_esc(item.get("verification_reason") or "Verified by claim-support check.")}'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    with rej_tab:
        if not rejected:
            st.info("No findings were rejected during quote matching or claim verification.")
        for item in rejected:
            sid = item.get("source_id", "S?")
            stage = str(item.get("rejection_stage") or "unknown").replace("_", " ").title()
            verdict = str(item.get("verdict") or "rejected").replace("_", " ").upper()
            st.markdown(
                f'<div class="evidence-card-rejected">'
                f'<div>'
                f'<span class="badge badge-red">{_esc(verdict)}</span>'
                f'<span class="badge badge-slate">[{_esc(sid)}]</span>'
                f'<span class="badge badge-yellow">{_esc(stage)}</span>'
                f'</div>'
                f'<div class="evidence-claim">{_esc(item.get("claim") or "(Empty claim)")}</div>'
                f'<div class="evidence-quote evidence-quote-rejected">“{_esc(item.get("evidence_quote") or "(No quote provided)")}”</div>'
                f'<div class="evidence-meta">'
                f'<strong>Source:</strong> {_esc(item.get("title") or sid)}<br>'
                f'<strong>Reason:</strong> {_esc(item.get("rejection_reason") or "Did not pass verification.")}'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )


def render_topic_coverage(state: dict[str, Any]) -> None:
    """Render actual topic-coverage breakdown bar and dark table."""
    st.markdown('<div class="section-heading">Topic Coverage Assessment</div>', unsafe_allow_html=True)
    coverage_items = state.get("coverage_items") or []
    coverage_error = sanitize_error_text(state.get("coverage_error") or "")

    if coverage_error:
        st.warning(coverage_error)

    if not coverage_items:
        st.info("No topic coverage assessment is available for this run.")
        return

    counts = {"covered": 0, "partially_covered": 0, "not_covered": 0}
    for item in coverage_items:
        status = str(item.get("status") or "not_covered").lower()
        counts[status if status in counts else "not_covered"] += 1

    total = len(coverage_items)
    c_pct = (counts["covered"] / total) * 100
    p_pct = (counts["partially_covered"] / total) * 100
    n_pct = (counts["not_covered"] / total) * 100

    st.markdown(
        f'<div class="cov-bar-wrap">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;">'
        f'<span style="font-size:0.84rem;font-weight:600;color:#F8FAFC;">Coverage Distribution ({total} assessed aspect{"s" if total != 1 else ""})</span>'
        f'<span class="table-muted">{counts["covered"]} covered · {counts["partially_covered"]} partial · {counts["not_covered"]} not covered</span>'
        f'</div>'
        f'<div class="cov-bar">'
        f'<div class="cov-seg-covered" style="width:{c_pct:.2f}%;"></div>'
        f'<div class="cov-seg-partial" style="width:{p_pct:.2f}%;"></div>'
        f'<div class="cov-seg-none" style="width:{n_pct:.2f}%;"></div>'
        f'</div>'
        f'<div class="cov-legend">'
        f'<span><span class="pdot pdot-done" style="margin-right:0.35rem;"></span>Covered ({counts["covered"]})</span>'
        f'<span><span class="pdot pdot-warning" style="margin-right:0.35rem;"></span>Partially Covered ({counts["partially_covered"]})</span>'
        f'<span><span class="pdot pdot-error" style="margin-right:0.35rem;"></span>Not Covered ({counts["not_covered"]})</span>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    badge_map = {
        "covered": ("COVERED", "badge-green"),
        "partially_covered": ("PARTIALLY COVERED", "badge-yellow"),
        "not_covered": ("NOT COVERED", "badge-red"),
    }

    rows_html = []
    for item in coverage_items:
        raw_status = str(item.get("status") or "not_covered").lower()
        b_label, b_cls = badge_map.get(raw_status, ("NOT COVERED", "badge-red"))
        src_ids = item.get("supporting_source_ids") or []
        src_html = (
            " ".join(f'<span class="badge badge-cyan">{_esc(s)}</span>' for s in src_ids)
            if src_ids
            else '<span class="table-muted">None</span>'
        )
        rows_html.append(
            "<tr>"
            f'<td style="min-width:190px;font-weight:600;color:#F8FAFC;">{_esc(item.get("aspect", ""))}</td>'
            f'<td><span class="badge {b_cls}">{_esc(b_label)}</span></td>'
            f'<td>{src_html}</td>'
            f'<td>{_esc(item.get("reason", ""))}</td>'
            "</tr>"
        )

    st.markdown(
        '<div class="dark-table-wrap">'
        '<table class="dark-table">'
        '<thead><tr>'
        '<th>Research Area</th>'
        '<th>Status</th>'
        '<th>Sources</th>'
        '<th>Explanation</th>'
        '</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        '</table>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_final_report(state: dict[str, Any]) -> None:
    """Render the dark reading panel, citation status banner, and exports."""
    st.markdown('<div class="section-heading">Final Research Report</div>', unsafe_allow_html=True)

    citation_status = str(state.get("citation_validation_status") or "").lower()
    citation_issues = state.get("citation_issues") or []
    report_raw = str(state.get("final_report") or "")
    sources = state.get("sources") or []
    topic_slug = re.sub(r"[^a-z0-9]+", "_", str(state.get("topic") or "research").lower()).strip("_")[:50] or "research"

    if citation_status == "passed":
        st.success("Citation Validation PASSED — Every cited source ID matches eligible, verified evidence.")
    elif citation_status == "failed":
        issue_text = "; ".join(sanitize_error_text(i) for i in citation_issues)
        st.error(
            f"Citation Validation FAILED — This report is withheld and should not be treated as verified. {issue_text}"
        )
    elif citation_status == "not_run_no_evidence":
        st.warning("Citation validation was not run because no findings passed evidence verification.")
    elif report_raw.startswith("Report generation failed:"):
        st.error(sanitize_error_text(report_raw))

    if not report_raw:
        st.info("No report text was generated for this run.")
        return

    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button(
            label="Download Markdown",
            data=report_raw.encode("utf-8"),
            file_name=f"{topic_slug}_report.md",
            mime="text/markdown",
            width="stretch",
        )
    with c2:
        st.download_button(
            label="Download TXT",
            data=report_markdown_to_plain_text(report_raw).encode("utf-8"),
            file_name=f"{topic_slug}_report.txt",
            mime="text/plain",
            width="stretch",
        )
    with c3:
        st.download_button(
            label="Download Source Register CSV",
            data=build_source_register_csv(sources).encode("utf-8"),
            file_name=f"{topic_slug}_sources.csv",
            mime="text/csv",
            width="stretch",
        )

    st.markdown("")
    with st.container(border=True):
        if citation_status == "passed":
            st.markdown(linkify_citations(report_raw, sources))
        else:
            st.markdown(report_raw)
