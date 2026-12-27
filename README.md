<div align="center">

# AI Research Agent

**Discover. Analyse. Verify. Research with intelligence.**

An evidence-grounded AI research assistant built with **LangGraph**, **LangChain**, **Groq LLMs**, **DDGS Web Search**, and a dark-theme **Streamlit** dashboard.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1.2-1C3C3C?style=for-the-badge)
![Groq](https://img.shields.io/badge/Groq-LLM_Fallback-F55036?style=for-the-badge)
![Streamlit](https://img.shields.io/badge/Streamlit-1.40+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)

</div>

---

## Overview

**AI Research Agent** takes a research topic, discovers sources across the web and news, extracts full HTML pages in parallel, filters them by publication date, verifies every extracted claim against verbatim source quotes, audits topic coverage, and generates a cited Markdown report — while withholding any report that fails citation validation.

It ships with two interfaces powered by the same LangGraph workflow:
- **Streamlit Web Dashboard** (`streamlit_app.py`) — dark-navy UI with live pipeline progress, structured result tabs, and report/source exports.
- **CLI Runner** (`python -m app.graph`) — interactive terminal workflow printing the source register, verification metrics, and final report.

---

## Key Features

- **6-Stage Stateful LangGraph Pipeline** — Deterministic workflow with live node-level streaming (`stream_mode="updates"`).
- **Resilient Web & News Search** — Uses `ddgs` across verified text backends (`yahoo`, `brave`, `duckduckgo`, `mojeek`, `startpage`) and news backends (`bing`, `duckduckgo`, `yahoo`), with automatic query cleanup, ad-redirect filtering, and recency-aware routing.
- **Safe Parallel Webpage Reading** — Concurrent HTML extraction (`ThreadPoolExecutor`) with public HTTP(S) / SSRF validation, PDF rejection, size caps, and publication-date extraction from `<meta>`, `<time>`, and JSON-LD metadata.
- **Two-Pass Evidence Verification** — Extracts findings **one source at a time**, checks **exact verbatim quotes in Python** (with Unicode quote/dash normalization), and runs an independent LLM claim-support pass. Separates **accepted** and **rejected** findings with reasons.
- **Automatic Groq 429 Model Failover** — Rotates cleanly across `openai/gpt-oss-20b` → `openai/gpt-oss-120b` → `qwen/qwen3.8-27b` with fast rate-limit failover, model-aware structured-output ordering (`json_schema` strict / `function_calling`), and bounded retry backoff.
- **Topic Coverage Audit** — Compares requested topic aspects against accepted evidence (`covered`, `partially_covered`, `not_covered`) with supporting source IDs and explanations.
- **Citation Validation Gate** — Normalizes full-width brackets (`【S1】` → `[S1]`), parses single and combined citations (`[S1]`, `[S1, S2]`, `[S1; S2]`), and withholds reports citing invalid or ineligible sources.
- **Dark-Theme Research Dashboard** — Responsive Streamlit interface with live stage tracker, 3×2 overview cards, dark HTML Source Register with status badges and expandable details, Accepted/Rejected evidence cards, coverage bar, dark reading panel with clickable citations, and `.md` / `.txt` / `.csv` downloads.

---

## Architecture

```mermaid
flowchart LR
    A(["START"]) --> B["search_sources<br/>Source Discovery"]
    B --> C["read_sources<br/>Parallel Source Reading"]
    C --> D["assess_evidence<br/>Evidence Assessment"]
    D --> E["assess_coverage<br/>Topic Coverage"]
    E --> F["finalize<br/>Report Generation"]
    F --> G["validate_citations<br/>Citation Validation"]
    G --> H(["END"])
```

| LangGraph Node | Module | Responsibility |
|---|---|---|
| `search_sources` | `app/source_discovery.py` | Discovers, deduplicates, and heuristically ranks URLs |
| `read_sources` | `app/source_reader.py` | Fetches HTML pages in parallel and evaluates date eligibility |
| `assess_evidence` | `app/evidence_assessment.py` | Extracts per-source findings, checks verbatim quotes, verifies claims |
| `assess_coverage` | `app/coverage_assessment.py` | Audits topic aspects against verified evidence |
| `finalize` | `app/reporting.py` | Writes a cited Markdown report strictly from verified findings |
| `validate_citations` | `app/reporting.py` | Verifies every cited source ID corresponds to eligible evidence |

The UI layer (`streamlit_app.py` and `ui/`) is strictly decoupled from `app/` — no backend module imports Streamlit.

---

## Project Structure

```text
Research_Agent/
├── streamlit_app.py            # Dark-theme Streamlit dashboard entrypoint
├── .streamlit/
│   └── config.toml             # Native Streamlit dark theme config
├── ui/
│   ├── __init__.py
│   ├── styles.py               # Reusable dark-navy CSS & typography
│   └── components.py           # Header, stepper, metrics, tables, cards & exports
├── app/
│   ├── graph.py                # LangGraph state, workflow, CLI & streaming runner
│   ├── research_config.py      # Shared search/reading limits
│   ├── source_discovery.py     # Search & source ranking node
│   ├── source_reader.py        # Parallel webpage reading node
│   ├── source_quality.py       # Domain heuristic scoring & date eligibility rules
│   ├── evidence_assessment.py  # Per-source extraction & claim-support verification
│   ├── coverage_assessment.py  # Research-topic coverage audit node
│   ├── reporting.py            # Report generation & citation validation nodes
│   ├── research_quality.py     # URL canonicalization, date parsing & text helpers
│   ├── llm/
│   │   ├── __init__.py
│   │   └── llm.py              # Groq client pool & 429 multi-model fallback helpers
│   └── tools/
│       ├── __init__.py
│       ├── research_tools.py   # DDGS web & news search tool
│       └── web_reader_tool.py  # Requests + BeautifulSoup HTML & date extractor
├── requirements.txt
├── record.md                   # Project learning & progress log
└── README.md
```

---

## Tech Stack

- **Language:** Python 3.12
- **Orchestration:** LangGraph
- **LLM Framework:** LangChain (`langchain-core`, `langchain-groq`)
- **LLM Inference:** Groq (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`)
- **Web Search:** `ddgs` (text & news backends)
- **Web Extraction:** `requests` + `beautifulsoup4`
- **Frontend:** Streamlit (dark-navy theme)
- **Config:** `python-dotenv`

---

## Getting Started

### 1. Clone the repository
```bash
git clone https://github.com/CloudFlamedev/Research_Agent.git
cd Research_Agent
```

### 2. Create and activate a virtual environment
```bash
python3 -m venv venv
source venv/bin/activate        # Linux / macOS
# venv\Scripts\activate         # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure your Groq API key
Create a `.env` file in the project root (already ignored by `.gitignore`):
```env
GROQ_API_KEY=your_groq_api_key_here
```
Get a key from the [Groq Console](https://console.groq.com/keys).

---

## Usage

### Streamlit Web Dashboard (Recommended)
```bash
streamlit run streamlit_app.py
```
Open `http://localhost:8501`, enter a research topic (or click one of the suggested topics), and click **Start Research**.

Once finished, explore the results across 5 tabs:
1. **Research Overview** — metric cards, diagnostics, and pipeline run summary
2. **Sources** — dark Source Register table with clickable links, status badges, and expandable details
3. **Evidence Assessment** — separate Accepted and Rejected findings with exact quotes and reasons
4. **Topic Coverage** — distribution bar and coverage audit table
5. **Final Research Report** — rendered Markdown with clickable citations and **Markdown / TXT / CSV** downloads

### CLI Mode
```bash
python -m app.graph
```
> Always run CLI mode with `-m app.graph` from the repository root so Python resolves `app.*` imports properly.

---

## Configuration

Shared pipeline limits live in `app/research_config.py`:

| Setting | Default | Description |
|---|---|---|
| `MAX_SEARCH_RESULTS` | `7` | Max unique URLs kept per search |
| `MAX_READ_ATTEMPTS` | `7` | Max pages attempted by the reader |
| `TARGET_ELIGIBLE_SOURCES` | `3` | Stop reading once enough date-eligible pages are extracted |
| `PARALLEL_READ_WORKERS` | `3` | Worker threads for concurrent page reads |
| `MIN_CONTENT_CHARS` | `200` | Minimum extracted text length to accept a page |

Groq fallback order is defined in `app/llm/llm.py`:
1. `openai/gpt-oss-20b` *(primary — supports strict JSON Schema)*
2. `openai/gpt-oss-120b` *(fallback — supports strict JSON Schema)*
3. `qwen/qwen3.8-27b` *(fallback — supports function calling & JSON Schema)*

---

## Notes & Current Limitations

- **Heuristic quality scores:** Domain scores (`0–100`) are transparent rule-based hints used only to prioritize reading order — they are **not** factual accuracy or reputation rankings.
- **Strict publication-date filtering:** Topics mentioning a year (e.g., `2026`) or recency keywords (`latest`, `recent`, `current`) require parsed metadata publication dates; pages without `<meta>`, `<time>`, or JSON-LD dates are marked `date_unknown` and excluded from evidence.
- **HTML only:** `web_reader_tool.py` currently skips PDFs and non-HTML responses.
- **Free search scraping:** Unauthenticated `ddgs` backends may occasionally throttle repeated identical queries; news/text cross-fallback mitigates most transient failures.

---

## Roadmap

- [ ] PDF extraction support
- [ ] Optional API-backed search provider for higher reliability
- [ ] Research history & persistence with **PostgreSQL**
- [ ] REST API layer with **FastAPI**
- [ ] Containerized deployment (Docker)

---

## License

This project is intended for educational and portfolio use. Add a `LICENSE` file if you plan to distribute it under a specific open-source license.
