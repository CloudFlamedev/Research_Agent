# AI Research Agent — Project Record

## Project Goal
Build a practical AI Research Agent with Python, LangChain, Groq, and LangGraph. The agent will accept a research question, search the web, read relevant pages, analyse the collected information, and produce a cited research report.

## Learning and implementation rules
- Learn each concept while implementing the project.
- Use simple, direct explanations and small practical steps.
- Build and test each Python tool independently before connecting it to an LLM.
- Keep this as the single progress record and update it at each project milestone.
- Do not use security-agent or ITDR examples.

## Planned technology stack
| Component | Technology | Purpose |
|---|---|---|
| Language | Python | Application code |
| LLM provider | Groq | Model inference |
| Model | `openai/gpt-oss-20b` | Reasoning and tool selection |
| LLM framework | LangChain | Model and tool integration |
| Orchestration | LangGraph | Stateful agent workflow |
| Search | `ddgs` package, Google backend currently tested | Find webpages |
| Web extraction | `requests` + `beautifulsoup4` | Read webpage text |
| Later backend | FastAPI | Expose the research workflow as an API |
| Later storage | PostgreSQL | Store research history and reports |

## Current project structure
```text
Research_Agent/
├── app/
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── research_tools.py
│   │   └── web_reader_tool.py
│   └── main.py
├── venv/
├── .env
├── README.md
└── requirements.txt
```

## Progress

### Stage 1 — Build the basic research tools: COMPLETE

#### 1. Web search tool
- File: `app/tools/research_tools.py`
- Function: `web_search(query, max_results=5)`
- Uses the `ddgs` Python package.
- DuckDuckGo/Mojeek requests timed out or returned no results during initial testing.
- Switching the backend to `google` produced search results successfully.
- Search output includes a result title, URL, and snippet.

#### 2. Web reader tool
- File: `app/tools/web_reader_tool.py`
- Function: `web_reader(url)`
- Uses `requests` to fetch a webpage and `BeautifulSoup` to extract readable text.
- Successfully fetched and printed content from a search result page (the AI Handbook Generative AI trends guide).
- The test displayed extracted webpage text in the terminal.

#### 3. Integration test
- File: `app/main.py`
- Tested a flow that searches the web, selects the first result URL, reads that page, and prints extracted content.
- Screenshot from 6 December 2026 confirms that search and page extraction both work.

### Stage 2 — Connect the Groq LLM: NEXT

Planned tasks:
1. Load `GROQ_API_KEY` from `.env` with `python-dotenv`.
2. Create a `ChatGroq` model using `openai/gpt-oss-20b`.
3. Test a plain LLM request before adding tools.
4. Wrap the existing search and reader functions as LangChain tools with `@tool`.
5. Use `bind_tools()` and inspect the model's tool-call request.
6. Add application-side tool execution and return `ToolMessage` results to the LLM.

## Key concepts already covered
- An LLM generates responses; an agent application can use an LLM to choose and coordinate actions.
- A tool is a function that performs a specific task.
- With function/tool calling, the LLM returns a structured request. The application executes the Python function.
- `bind_tools()` exposes tool definitions to the model. It does not execute the tools by itself.
- A typical tool cycle is: model tool-call request → application executes tool → application returns tool result → model generates a response or requests another tool.

## Known issue / implementation note
- The `ddgs` search backend was unreliable with its initial default/automatic backend in this environment. The user confirmed that changing the backend to Google returned results.
- Search backends may behave differently across networks and over time. Keep timeout and exception handling in the search tool.

## Future milestones
- Stage 3: Complete LangChain tool execution loop.
- Stage 4: Build a LangChain Research Agent.
- Stage 5: Move orchestration into LangGraph (state, nodes, edges, conditional routing).
- Stage 6: Improve research quality (multiple queries, reading multiple sources, source tracking, synthesis, and review).
- Stage 7: Add research history and persistence.
- Stage 8: Add a FastAPI interface and containerized deployment.

## References
- Groq tool-use documentation: https://console.groq.com/docs/tool-use/overview
- Groq supported models: https://console.groq.com/docs/models
- LangChain `ChatGroq` reference: https://reference.langchain.com/python/langchain-groq/chat_models/ChatGroq
