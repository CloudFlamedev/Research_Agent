"""Premium dark-navy theme CSS for the AI Research Agent Streamlit dashboard."""

import streamlit as st


CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    :root {
        --bg-main: #0B0F19;
        --bg-sidebar: #101624;
        --bg-content: #111827;
        --bg-card: #151C2C;
        --bg-card-2: #1A2335;
        --accent-violet: #8B5CF6;
        --accent-cyan: #06B6D4;
        --text-primary: #F8FAFC;
        --text-secondary: #94A3B8;
        --text-muted: #64748B;
        --border: #273449;
        --success: #22C55E;
        --warning: #F59E0B;
        --orange: #F97316;
        --error: #EF4444;
    }

    /* ---------- Global dark canvas ---------- */
    html, body, [class*="css"], .stApp {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        color: var(--text-primary);
    }

    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background-color: var(--bg-main) !important;
        background-image:
            radial-gradient(ellipse 65% 40% at 20% 0%, rgba(139, 92, 246, 0.08), transparent 65%),
            radial-gradient(ellipse 55% 35% at 85% 5%, rgba(6, 182, 212, 0.06), transparent 60%);
        color: var(--text-primary) !important;
    }

    [data-testid="stHeader"],
    [data-testid="stToolbar"],
    [data-testid="stDecoration"],
    [data-testid="stBottom"] {
        background-color: transparent !important;
    }

    [data-testid="stDecoration"] {
        background-image: linear-gradient(90deg, #8B5CF6, #06B6D4) !important;
        height: 2px !important;
    }

    .block-container {
        max-width: 1220px;
        padding-top: 1.6rem;
        padding-bottom: 3rem;
        padding-left: 2rem;
        padding-right: 2rem;
    }

    /* Scrollbar styling */
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: #0B0F19; }
    ::-webkit-scrollbar-thumb { background: #273449; border-radius: 999px; }
    ::-webkit-scrollbar-thumb:hover { background: #334155; }

    /* ---------- Sidebar ---------- */
    section[data-testid="stSidebar"],
    section[data-testid="stSidebar"] > div,
    [data-testid="stSidebarContent"] {
        background-color: var(--bg-sidebar) !important;
        border-right: 1px solid var(--border);
    }

    section[data-testid="stSidebar"] hr {
        border-color: var(--border) !important;
        margin: 0.9rem 0 !important;
    }

    .sidebar-brand {
        display: flex;
        align-items: center;
        gap: 0.72rem;
        padding: 0.25rem 0 1rem 0;
        margin-bottom: 0.85rem;
        border-bottom: 1px solid var(--border);
    }

    .sidebar-brand-icon {
        width: 38px;
        height: 38px;
        border-radius: 11px;
        background: linear-gradient(135deg, #8B5CF6 0%, #06B6D4 100%);
        color: #FFFFFF;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        box-shadow: 0 4px 14px rgba(139, 92, 246, 0.30);
    }

    .sidebar-brand-title {
        font-size: 1rem;
        font-weight: 700;
        color: var(--text-primary);
        line-height: 1.25;
        letter-spacing: -0.01em;
    }

    .sidebar-brand-sub {
        font-size: 0.74rem;
        color: var(--text-secondary);
        margin-top: 0.1rem;
    }

    .sidebar-section-label {
        font-size: 0.69rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: var(--text-muted);
        margin: 0.65rem 0 0.4rem 0.25rem;
    }

    /* Sidebar radio styled as SaaS navigation */
    section[data-testid="stSidebar"] [role="radiogroup"] {
        gap: 0.32rem !important;
    }

    section[data-testid="stSidebar"] [role="radiogroup"] > label {
        background: transparent !important;
        border: 1px solid transparent !important;
        border-radius: 10px !important;
        padding: 0.52rem 0.75rem !important;
        margin: 0 !important;
        cursor: pointer;
        transition: background-color 0.18s ease, border-color 0.18s ease;
    }

    section[data-testid="stSidebar"] [role="radiogroup"] > label:hover {
        background: rgba(139, 92, 246, 0.09) !important;
        border-color: rgba(139, 92, 246, 0.22) !important;
    }

    section[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) {
        background: linear-gradient(90deg, rgba(139, 92, 246, 0.20) 0%, rgba(6, 182, 212, 0.08) 100%) !important;
        border-color: rgba(139, 92, 246, 0.45) !important;
        box-shadow: inset 3px 0 0 #8B5CF6;
    }

    section[data-testid="stSidebar"] [role="radiogroup"] > label > div:first-child {
        display: none !important;
    }

    section[data-testid="stSidebar"] [role="radiogroup"] > label p {
        color: var(--text-secondary) !important;
        font-size: 0.9rem !important;
        font-weight: 500 !important;
        margin: 0 !important;
    }

    section[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) p {
        color: var(--text-primary) !important;
        font-weight: 600 !important;
    }

    .pipeline-box {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 0.9rem 0.95rem;
        margin-top: 0.9rem;
    }

    .pipeline-title {
        font-size: 0.71rem;
        font-weight: 700;
        letter-spacing: 0.07em;
        text-transform: uppercase;
        color: var(--text-secondary);
        margin-bottom: 0.6rem;
    }

    .pipeline-step {
        font-size: 0.81rem;
        color: var(--text-secondary);
        padding: 0.24rem 0;
        display: flex;
        align-items: center;
        gap: 0.55rem;
        line-height: 1.35;
    }

    .pipeline-step-done { color: #CBD5E1; }
    .pipeline-step-error { color: #FCA5A5; }
    .pipeline-step-active { color: #F8FAFC; font-weight: 600; }

    .pdot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        display: inline-block;
        flex-shrink: 0;
    }
    .pdot-pending { background: #475569; }
    .pdot-done { background: var(--success); box-shadow: 0 0 8px rgba(34, 197, 94, 0.45); }
    .pdot-running { background: var(--accent-cyan); box-shadow: 0 0 8px rgba(6, 182, 212, 0.65); }
    .pdot-warning { background: var(--warning); }
    .pdot-error { background: var(--error); }

    /* ---------- Hero Header ---------- */
    .hero-card {
        background: linear-gradient(135deg, rgba(21, 28, 44, 0.96) 0%, rgba(17, 24, 39, 0.98) 100%);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 1.35rem 1.65rem;
        margin-bottom: 1.2rem;
        position: relative;
        overflow: hidden;
    }

    .hero-card::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 2px;
        background: linear-gradient(90deg, #8B5CF6 0%, #06B6D4 100%);
        opacity: 0.9;
    }

    .hero-row {
        display: flex;
        align-items: center;
        gap: 0.95rem;
    }

    .hero-logo {
        width: 44px;
        height: 44px;
        border-radius: 12px;
        background: linear-gradient(135deg, #8B5CF6 0%, #06B6D4 100%);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        box-shadow: 0 6px 20px rgba(139, 92, 246, 0.28);
    }

    .hero-title {
        font-size: 1.75rem;
        font-weight: 800;
        letter-spacing: -0.025em;
        color: var(--text-primary);
        margin: 0;
        line-height: 1.18;
    }

    .hero-title-accent {
        background: linear-gradient(90deg, #A78BFA 0%, #22D3EE 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    .hero-subtitle {
        font-size: 0.94rem;
        color: var(--text-secondary);
        margin: 0.22rem 0 0 0;
        line-height: 1.45;
    }

    .eyebrow {
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #A78BFA;
        margin-bottom: 0.25rem;
    }

    .section-heading {
        font-size: 1.08rem;
        font-weight: 700;
        color: var(--text-primary);
        margin: 0.15rem 0 0.7rem 0;
        letter-spacing: -0.01em;
    }

    .muted-label {
        font-size: 0.8rem;
        color: var(--text-muted);
        font-weight: 500;
    }

    /* ---------- Inputs & Textarea ---------- */
    [data-testid="stTextArea"] > div,
    [data-testid="stTextArea"] [data-baseweb="textarea"],
    [data-testid="stTextArea"] [data-baseweb="base-input"] {
        background-color: var(--bg-card) !important;
        border-color: var(--border) !important;
        border-radius: 12px !important;
    }

    [data-testid="stTextArea"] textarea {
        background-color: var(--bg-card) !important;
        color: var(--text-primary) !important;
        caret-color: var(--accent-cyan) !important;
        font-size: 0.96rem !important;
        line-height: 1.55 !important;
        padding: 0.95rem 1.05rem !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    }

    [data-testid="stTextArea"] textarea::placeholder {
        color: var(--text-muted) !important;
        opacity: 1 !important;
    }

    [data-testid="stTextArea"] textarea:hover {
        border-color: #3B4D6B !important;
    }

    [data-testid="stTextArea"] textarea:focus {
        border-color: var(--accent-violet) !important;
        box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.20) !important;
        outline: none !important;
    }

    /* ---------- Buttons ---------- */
    div.stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #8B5CF6 0%, #06B6D4 100%) !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 11px !important;
        font-weight: 700 !important;
        font-size: 0.94rem !important;
        padding: 0.62rem 1.45rem !important;
        box-shadow: 0 4px 16px rgba(139, 92, 246, 0.28) !important;
        transition: transform 0.16s ease, box-shadow 0.16s ease, opacity 0.16s ease !important;
    }

    div.stButton > button[kind="primary"]:hover:not(:disabled) {
        transform: translateY(-1px);
        box-shadow: 0 6px 22px rgba(6, 182, 212, 0.32) !important;
    }

    div.stButton > button[kind="primary"]:disabled {
        opacity: 0.45 !important;
        cursor: not-allowed !important;
        box-shadow: none !important;
    }

    div.stButton > button[kind="secondary"] {
        background-color: var(--bg-card-2) !important;
        color: #CBD5E1 !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        font-size: 0.83rem !important;
        font-weight: 500 !important;
        padding: 0.48rem 0.78rem !important;
        transition: border-color 0.18s ease, background-color 0.18s ease, color 0.18s ease !important;
    }

    div.stButton > button[kind="secondary"]:hover:not(:disabled) {
        background-color: rgba(139, 92, 246, 0.12) !important;
        border-color: rgba(139, 92, 246, 0.55) !important;
        color: var(--text-primary) !important;
    }

    /* Download buttons */
    [data-testid="stDownloadButton"] > button {
        background-color: var(--bg-card-2) !important;
        color: var(--text-primary) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        font-size: 0.85rem !important;
        font-weight: 600 !important;
        padding: 0.52rem 0.9rem !important;
        transition: border-color 0.18s ease, background-color 0.18s ease !important;
    }

    [data-testid="stDownloadButton"] > button:hover {
        background-color: rgba(6, 182, 212, 0.12) !important;
        border-color: rgba(6, 182, 212, 0.55) !important;
        color: #FFFFFF !important;
    }

    /* ---------- Metric Cards ---------- */
    .metric-card {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 14px;
        padding: 1rem 1.12rem;
        margin-bottom: 0.7rem;
        height: 100%;
        transition: border-color 0.2s ease, transform 0.2s ease, background-color 0.2s ease;
    }

    .metric-card:hover {
        border-color: rgba(139, 92, 246, 0.45);
        background: var(--bg-card-2);
        transform: translateY(-1px);
    }

    .metric-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 0.45rem;
    }

    .metric-label {
        font-size: 0.74rem;
        font-weight: 600;
        color: var(--text-secondary);
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    .metric-icon {
        width: 28px;
        height: 28px;
        border-radius: 8px;
        background: rgba(139, 92, 246, 0.14);
        border: 1px solid rgba(139, 92, 246, 0.24);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 0.85rem;
        color: #C4B5FD;
    }

    .metric-value {
        font-size: 1.65rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: var(--text-primary);
        line-height: 1.18;
    }

    .metric-sub {
        font-size: 0.77rem;
        color: var(--text-muted);
        margin-top: 0.3rem;
        line-height: 1.35;
    }

    .val-ok { color: var(--success); }
    .val-fail { color: var(--error); }
    .val-warn { color: var(--warning); }
    .val-violet { color: #C4B5FD; }
    .val-cyan { color: #67E8F9; }

    /* ---------- Badges ---------- */
    .badge {
        display: inline-flex;
        align-items: center;
        gap: 0.28rem;
        padding: 0.18rem 0.56rem;
        border-radius: 999px;
        font-size: 0.71rem;
        font-weight: 600;
        letter-spacing: 0.02em;
        line-height: 1.4;
        white-space: nowrap;
        margin-right: 0.3rem;
    }

    .badge-green {
        background: rgba(34, 197, 94, 0.14);
        color: #4ADE80;
        border: 1px solid rgba(34, 197, 94, 0.30);
    }

    .badge-red {
        background: rgba(239, 68, 68, 0.14);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.30);
    }

    .badge-yellow {
        background: rgba(245, 158, 11, 0.14);
        color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.30);
    }

    .badge-orange {
        background: rgba(249, 115, 22, 0.15);
        color: #FB923C;
        border: 1px solid rgba(249, 115, 22, 0.32);
    }

    .badge-violet {
        background: rgba(139, 92, 246, 0.16);
        color: #C4B5FD;
        border: 1px solid rgba(139, 92, 246, 0.32);
    }

    .badge-cyan {
        background: rgba(6, 182, 212, 0.14);
        color: #67E8F9;
        border: 1px solid rgba(6, 182, 212, 0.30);
    }

    .badge-slate {
        background: rgba(100, 116, 139, 0.16);
        color: #CBD5E1;
        border: 1px solid rgba(100, 116, 139, 0.28);
    }

    /* ---------- Vertical Stepper / Progress Tracker ---------- */
    @keyframes stagePulse {
        0%, 100% { box-shadow: 0 0 0 0 rgba(6, 182, 212, 0.55); }
        50% { box-shadow: 0 0 0 6px rgba(6, 182, 212, 0.0); }
    }

    .stepper {
        display: flex;
        flex-direction: column;
        gap: 0.42rem;
    }

    .stage-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        padding: 0.58rem 0.85rem;
        border: 1px solid var(--border);
        border-radius: 11px;
        background: var(--bg-card);
        transition: border-color 0.2s ease, background-color 0.2s ease;
    }

    .stage-row-active {
        border-color: rgba(6, 182, 212, 0.55);
        background: linear-gradient(90deg, rgba(139, 92, 246, 0.13) 0%, rgba(6, 182, 212, 0.09) 100%);
    }

    .stage-row-done {
        border-color: rgba(34, 197, 94, 0.32);
        background: rgba(34, 197, 94, 0.06);
    }

    .stage-row-warn {
        border-color: rgba(245, 158, 11, 0.35);
        background: rgba(245, 158, 11, 0.06);
    }

    .stage-row-error {
        border-color: rgba(239, 68, 68, 0.38);
        background: rgba(239, 68, 68, 0.07);
    }

    .stage-left {
        display: flex;
        align-items: center;
        gap: 0.65rem;
        min-width: 0;
    }

    .stage-dot {
        width: 10px;
        height: 10px;
        border-radius: 50%;
        flex-shrink: 0;
    }

    .stage-dot-pending { background: #475569; }
    .stage-dot-running { background: #06B6D4; animation: stagePulse 1.6s infinite; }
    .stage-dot-done { background: var(--success); }
    .stage-dot-warning { background: var(--warning); }
    .stage-dot-error { background: var(--error); }

    .stage-name {
        font-size: 0.89rem;
        font-weight: 600;
        color: var(--text-primary);
    }

    .stage-desc {
        font-size: 0.8rem;
        color: var(--text-secondary);
        margin-top: 0.08rem;
    }

    /* Progress bar gradient */
    [data-testid="stProgress"] > div > div > div {
        background-color: var(--bg-card-2) !important;
        border-radius: 999px !important;
    }

    [data-testid="stProgress"] > div > div > div > div {
        background: linear-gradient(90deg, #8B5CF6 0%, #06B6D4 100%) !important;
        border-radius: 999px !important;
    }

    [data-testid="stProgress"] p {
        color: var(--text-secondary) !important;
        font-size: 0.82rem !important;
    }

    /* ---------- Dark Tables (Source Register & Topic Coverage) ---------- */
    .dark-table-wrap {
        width: 100%;
        overflow-x: auto;
        border: 1px solid var(--border);
        border-radius: 13px;
        background: var(--bg-card);
        margin-bottom: 0.8rem;
    }

    .dark-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.85rem;
        color: var(--text-primary);
    }

    .dark-table thead th {
        background: var(--bg-card-2);
        color: var(--text-secondary);
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        text-align: left;
        padding: 0.75rem 0.85rem;
        border-bottom: 1px solid var(--border);
        white-space: nowrap;
    }

    .dark-table tbody td {
        padding: 0.72rem 0.85rem;
        border-bottom: 1px solid rgba(39, 52, 73, 0.7);
        vertical-align: top;
        color: #E2E8F0;
        line-height: 1.45;
    }

    .dark-table tbody tr:last-child td {
        border-bottom: none;
    }

    .dark-table tbody tr:hover td {
        background: rgba(139, 92, 246, 0.05);
    }

    .dark-table a {
        color: #67E8F9;
        text-decoration: none;
        font-weight: 500;
    }

    .dark-table a:hover {
        color: #A5F3FC;
        text-decoration: underline;
    }

    .table-muted {
        color: var(--text-secondary);
        font-size: 0.8rem;
    }

    /* ---------- Evidence Cards ---------- */
    .evidence-card {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 13px;
        padding: 1.05rem 1.2rem;
        margin-bottom: 0.85rem;
        transition: border-color 0.18s ease;
    }

    .evidence-card:hover {
        border-color: rgba(139, 92, 246, 0.45);
    }

    .evidence-card-rejected {
        background: var(--bg-card);
        border: 1px solid rgba(239, 68, 68, 0.28);
        border-radius: 13px;
        padding: 1.05rem 1.2rem;
        margin-bottom: 0.85rem;
    }

    .evidence-claim {
        font-size: 0.96rem;
        font-weight: 600;
        color: var(--text-primary);
        margin: 0.45rem 0 0.6rem 0;
        line-height: 1.5;
    }

    .evidence-quote {
        background: var(--bg-card-2);
        border-left: 3px solid var(--accent-violet);
        border-radius: 0 9px 9px 0;
        padding: 0.7rem 0.95rem;
        font-size: 0.88rem;
        color: #CBD5E1;
        font-style: italic;
        margin: 0.35rem 0 0.65rem 0;
        line-height: 1.55;
    }

    .evidence-quote-rejected {
        border-left-color: var(--error);
    }

    .evidence-meta {
        font-size: 0.81rem;
        color: var(--text-secondary);
        line-height: 1.5;
    }

    .evidence-meta a {
        color: #67E8F9;
        text-decoration: none;
        font-weight: 500;
    }

    .evidence-meta a:hover {
        text-decoration: underline;
    }

    /* ---------- Coverage Stacked Bar ---------- */
    .cov-bar-wrap {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 0.9rem 1.1rem;
        margin-bottom: 0.9rem;
    }

    .cov-bar {
        display: flex;
        height: 10px;
        border-radius: 999px;
        overflow: hidden;
        background: var(--bg-card-2);
        margin: 0.55rem 0 0.5rem 0;
    }

    .cov-seg-covered { background: var(--success); }
    .cov-seg-partial { background: var(--warning); }
    .cov-seg-none { background: var(--error); }

    .cov-legend {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
        font-size: 0.79rem;
        color: var(--text-secondary);
    }

    /* ---------- Expanders, Containers & Status ---------- */
    [data-testid="stExpander"],
    [data-testid="stExpander"] details {
        background-color: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
    }

    [data-testid="stExpander"] summary {
        color: var(--text-primary) !important;
        font-weight: 600 !important;
        padding: 0.7rem 0.95rem !important;
    }

    [data-testid="stExpander"] summary:hover {
        background-color: rgba(139, 92, 246, 0.07) !important;
    }

    [data-testid="stExpanderDetails"] {
        background-color: var(--bg-card) !important;
        border-top: 1px solid var(--border) !important;
        padding: 0.85rem 1rem !important;
    }

    [data-testid="stStatusWidget"],
    [data-testid="stStatus"] {
        background-color: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-radius: 13px !important;
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
    }

    /* ---------- Tabs ---------- */
    [data-baseweb="tab-list"] {
        gap: 0.35rem;
        border-bottom: 1px solid var(--border) !important;
        padding-bottom: 0;
        background: transparent !important;
    }

    button[data-baseweb="tab"] {
        background: transparent !important;
        color: var(--text-secondary) !important;
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        padding: 0.62rem 0.95rem !important;
        border-radius: 8px 8px 0 0 !important;
        border-bottom: 2px solid transparent !important;
        transition: color 0.16s ease, background-color 0.16s ease !important;
    }

    button[data-baseweb="tab"]:hover {
        color: var(--text-primary) !important;
        background: rgba(139, 92, 246, 0.07) !important;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: var(--text-primary) !important;
        border-bottom: 2px solid #8B5CF6 !important;
        background: rgba(139, 92, 246, 0.10) !important;
    }

    [data-baseweb="tab-highlight"] {
        background: linear-gradient(90deg, #8B5CF6 0%, #06B6D4 100%) !important;
    }

    /* ---------- Alerts ---------- */
    [data-testid="stAlert"] {
        background-color: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-radius: 11px !important;
        color: var(--text-primary) !important;
    }

    [data-testid="stAlert"] p {
        color: #E2E8F0 !important;
    }

    /* ---------- Markdown Report Typography ---------- */
    .report-body {
        font-size: 0.95rem;
        line-height: 1.72;
        color: #E2E8F0;
    }

    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stMarkdownContainer"] h4 {
        color: var(--text-primary) !important;
        letter-spacing: -0.015em;
    }

    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] li {
        color: #CBD5E1;
        line-height: 1.68;
    }

    [data-testid="stMarkdownContainer"] a {
        color: #67E8F9 !important;
        text-decoration: none;
    }

    [data-testid="stMarkdownContainer"] a:hover {
        text-decoration: underline;
    }

    [data-testid="stMarkdownContainer"] table {
        width: 100%;
        border-collapse: collapse;
        background: var(--bg-card-2);
        border: 1px solid var(--border);
        border-radius: 10px;
        overflow: hidden;
        margin: 0.8rem 0;
        font-size: 0.87rem;
    }

    [data-testid="stMarkdownContainer"] th {
        background: #1F2A40;
        color: var(--text-primary);
        padding: 0.6rem 0.75rem;
        border-bottom: 1px solid var(--border);
        text-align: left;
    }

    [data-testid="stMarkdownContainer"] td {
        padding: 0.55rem 0.75rem;
        border-bottom: 1px solid rgba(39, 52, 73, 0.7);
        color: #CBD5E1;
    }

    [data-testid="stMarkdownContainer"] code {
        background: var(--bg-card-2) !important;
        color: #C4B5FD !important;
        padding: 0.14rem 0.4rem !important;
        border-radius: 5px !important;
        font-size: 0.84em !important;
        border: 1px solid var(--border);
    }

    [data-testid="stMarkdownContainer"] pre {
        background: #0D1320 !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        padding: 0.85rem 1rem !important;
    }

    [data-testid="stMarkdownContainer"] pre code {
        background: transparent !important;
        border: none !important;
        color: #E2E8F0 !important;
        padding: 0 !important;
    }

    [data-testid="stCaptionContainer"] p {
        color: var(--text-secondary) !important;
    }

    /* Code preview / st.text */
    [data-testid="stText"], pre {
        background: #0D1320 !important;
        color: #CBD5E1 !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        padding: 0.75rem 0.9rem !important;
        font-size: 0.82rem !important;
        white-space: pre-wrap !important;
    }

    /* ---------- Responsive Adjustments ---------- */
    @media (max-width: 900px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
            padding-top: 1.1rem;
        }
        .hero-title { font-size: 1.45rem; }
        .metric-value { font-size: 1.4rem; }
    }
</style>
"""


def inject_styles() -> None:
    """Inject the application's dark-navy theme stylesheet."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
