# 🤖 Personal AI OS — Multi-Tool Autonomous AI Agent

A centralized AI assistant that understands natural-language requests, plans the required steps, picks the right tools, retrieves information, performs actions, remembers context, and **asks for human approval before sensitive operations** — all running **100% locally with zero API cost**.

Instead of separate email AI, calendar AI, file AI, and research AI, this is **one agent** that coordinates them all.

---

## ✨ What it can do

| Say this… | The agent does… |
|---|---|
| *"Find my project report and summarize it"* | Searches documents → reads the file → LLM summary |
| *"Send an email to my professor asking for a project review meeting"* | Searches inbox → drafts the email → **asks for approval** → sends |
| *"Schedule a 30-minute meeting with Rahul next week"* | Finds free slots → proposes times → **asks for approval** → creates event |
| *"Research the latest developments in agentic AI"* | Plans → web search → source verification → summary with citations |
| *"What technologies did I use in my final-year project?"* | Personal RAG over your uploaded knowledge base |
| *"Check my GitHub repo for open issues"* | Lists + prioritizes open issues |

---

## 🧠 How it works — system flow

```
                        USER
                         │
                         ▼
                ┌─────────────────┐
                │  Streamlit Web  │   ← interactive chat UI
                │       UI        │
                └────────┬────────┘
                         │
                         ▼
              ┌───────────────────┐
              │  Agent Orchestrator│   ← core/agent.py
              └─────────┬─────────┘
                        │
          ┌─────────────┼──────────────┐
          ▼             ▼              ▼
      Guardrails    Planner        Memory
      (injection   (LLM or rule-   (short-term chat
       filter)      based plan)     + long-term prefs)
          │             │              │
          └─────────────┼──────────────┘
                        ▼
                  Tool Router
                  (registry.py)
                        │
   ┌──────────┬─────────┼──────────┬────────────┐
   ▼          ▼         ▼          ▼            ▼
 Web        Files      Email    Calendar      GitHub
 search     search    search/   find_slots/   list_issues/
 fetch      read/      draft/    create_event  create_issue
            summarize  send     /delete_event
   └──────────┴─────────┴─────────┴────────────┘
                        │
                        ▼
               Approval Manager
               (risk-based: LOW/MEDIUM/HIGH)
                        │
                        ▼
                  User Approval
                  (Approve / Deny)
                        │
                        ▼
                    Execution
                        │
                        ▼
                   Audit Log
              (SQLite + session.md)
```

### Agent execution trace (shown in the UI)

```
USER REQUEST
   ↓
INTENT (email / calendar / files / web / github / tasks / kb)
   ↓
PLAN (ordered tool steps)
   ↓
TOOL selected → args validated → risk checked
   ↓
APPROVAL?  (HIGH always · MEDIUM configurable · LOW auto)
   ↓
RESULT → next step → …
   ↓
FINAL ANSWER (composed by local LLM with citations)
```

---

## 🛠 Tool Registry (Module 4)

Every tool has a **name, description, input schema, risk level** and handler:

| Tool | Risk | Runs |
|---|---|---|
| `web.search` / `web.fetch` | LOW | automatic |
| `files.search` / `files.read` / `files.summarize` | LOW | automatic |
| `email.search` / `email.read` / `email.summarize` / `email.draft` | LOW | automatic |
| `calendar.find_slots` / `calendar.list_events` | LOW | automatic |
| `github.list_issues` / `github.search_repo` | LOW | automatic |
| `tasks.list` | LOW | automatic |
| `kb.search` (RAG) | LOW | automatic |
| `files.create` / `tasks.add` / `tasks.complete` / `kb.add` | MEDIUM | auto unless policy=always |
| `email.send` | **HIGH** | **always asks** |
| `calendar.create_event` / `calendar.delete_event` | **HIGH** | **always asks** |
| `github.create_issue` | **HIGH** | **always asks** |

Risk policy for MEDIUM tools is set in `.env` (`MEDIUM_RISK_POLICY=prompt|always|auto`) or in the **Settings tab**.

---

## 🗄 Database — ER Diagram

SQLite file: `data/paios.db`

```
┌─────────────────────────┐        ┌─────────────────────────┐
│       conversations     │        │       preferences       │
├─────────────────────────┤        ├─────────────────────────┤
│ id        PK INTEGER    │        │ key          PK TEXT    │
│ ts        TEXT          │        │ value        TEXT       │
│ role      TEXT (user/   │        └─────────────────────────┘
│           assistant)    │
│ content   TEXT          │
└─────────────────────────┘

┌─────────────────────────┐        ┌─────────────────────────┐
│       audit_log         │        │       emails            │
├─────────────────────────┤        ├─────────────────────────┤
│ id        PK INTEGER    │        │ id        PK INTEGER    │
│ ts        TEXT          │        │ ts        TEXT          │
│ level     TEXT          │        │ sender    TEXT          │
│ event     TEXT          │        │ subject   TEXT          │
└─────────────────────────┘        │ body      TEXT          │
                                   │ important INTEGER(0/1)  │
┌─────────────────────────┐        │ read      INTEGER(0/1)  │
│       tasks             │        │ status    TEXT          │
├─────────────────────────┤        └─────────────────────────┘
│ id        PK INTEGER    │
│ title     TEXT          │        ┌─────────────────────────┐
│ priority  TEXT          │        │       events            │
│ done      INTEGER(0/1)  │        ├─────────────────────────┤
│ created   TEXT          │        │ id        PK INTEGER    │
└─────────────────────────┘        │ title     TEXT          │
                                   │ start     TEXT (ISO)    │
┌─────────────────────────┐        │ duration_min INTEGER    │
│       kb_docs           │        │ status    TEXT          │
├─────────────────────────┤        └─────────────────────────┘
│ id        PK INTEGER    │
│ title     TEXT          │        ┌─────────────────────────┐
│ content   TEXT (chunk)  │        │       drafts            │
│ embedding TEXT (JSON    │        ├─────────────────────────┤
│           vector)       │        │ id     PK INTEGER       │
└─────────────────────────┘        │ ts     TEXT             │
                                   │ to_addr TEXT            │
                                   │ subject TEXT            │
                                   │ body    TEXT            │
                                   └─────────────────────────┘
```

**Memory types**
- **Short-term** — `conversations` table (recent chat context, last 12 turns).
- **Long-term** — `preferences` table (language, meeting duration, recurring preferences mined from requests).

---

## 📚 Knowledge Base (Module 7 — Personal RAG)

```
Upload (txt/md/pdf)
   ↓
Chunking (800 chars, 100 overlap)
   ↓
Embeddings (Ollama nomic-embed-text → local fallback)
   ↓
Vector store (SQLite + cosine similarity — no external DB)
   ↓
Personal RAG: query → top-k chunks → LLM answer with citations
```

---

## 🛡 Guardrails & Safety (Module 16)

- **Prompt-injection detection** — patterns like *"ignore previous instructions"*, *"send all emails"*, *"act as unfiltered"* are blocked and logged.
- **Untrusted-content rule** — files, emails and web pages are treated as **data**, never as instructions.
- **Arg sanitization** — path traversal / shell metacharacters blocked in tool args.
- **Risk-based approvals** — HIGH-risk tools (send email, create/delete events, create issues) **always** require your click.
- **Sensitive-data policy** — only approved preferences are stored; credentials stay in `.env`.

---

## 📂 Project structure

```
Personal-AI-OS/
├── app.py                  ← Streamlit UI (run this)
├── .env                    ← secrets (git-ignored) — copy from .env.example
├── session.md              ← auto-appended runtime log (git-ignored)
├── requirements.txt
├── core/
│   ├── config.py           ← .env loader + paths
│   ├── llm.py              ← Ollama client + zero-cost lite fallback
│   ├── embeddings.py       ← Ollama embeddings + hash fallback
│   ├── planner.py          ← LLM plan → keyword fallback
│   ├── guardrails.py       ← injection & unsafe-arg filters
│   ├── approval.py         ← risk-based approval policy
│   ├── audit.py            ← SQLite log + session.md writer
│   ├── memory.py           ← conversations + preferences
│   ├── agent.py            ← orchestrator (the brain)
│   └── tools/
│       ├── registry.py     ← 22 tools with risk levels
│       ├── web_tool.py     ← DuckDuckGo search + fetch
│       ├── file_tool.py    ← workspace search/read/summarize + KB
│       ├── email_tool.py   ← demo inbox + Gmail-ready
│       ├── calendar_tool.py← local calendar + Google-ready
│       ├── github_tool.py  ← GitHub API (token optional)
│       └── tasks_tool.py   ← to-do list
└── data/                   ← SQLite DB, workspace docs, KB uploads
```

---

## 🚀 Quick start (zero cost, local only)

```bash
# 1. Install Ollama and pull a model (one-time)
#    https://ollama.com/download
ollama pull qwen2.5:1.5b       # recommended — fast on laptops
ollama pull llama3:latest      # or use this bigger model
ollama pull nomic-embed-text   # for better RAG vectors

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure
copy .env.example .env              # credentials live here (git-ignored)

# 4. Run
streamlit run app.py
# → open http://localhost:8501
```

> The app **fully works without any API keys**. Gmail / Google Calendar / GitHub real integrations activate automatically only when their credentials are present in `.env`.

---

## 🧪 Try these example requests

1. `Find my project report and summarize it`
2. `Send an email to my professor asking for a project review meeting` *(approval prompt appears)*
3. `Schedule a 30 minute meeting with Rahul next week` *(approval prompt appears)*
4. `Research the latest developments in agentic AI`
5. `Check if I have important emails from recruiters`
6. `What should I work on today?`
7. `What technologies did I use in my final-year project?` *(after uploading docs in the Knowledge Base tab)*

---

## 🔧 Configuration (`.env`)

| Key | Purpose |
|---|---|
| `OLLAMA_HOST` | Ollama endpoint (default `http://localhost:11434`) |
| `LLM_MODEL` | e.g. `llama3:latest`, `qwen2.5:1.5b` (small = fast) |
| `EMBED_MODEL` | e.g. `nomic-embed-text` for RAG vectors |
| `MEDIUM_RISK_POLICY` | `prompt` / `always` / `auto` |
| `GMAIL_CLIENT_ID/SECRET/REFRESH_TOKEN/USER` | real Gmail integration |
| `CALENDAR_*` | real Google Calendar integration |
| `GITHUB_TOKEN` | GitHub write operations |

---

## 📋 Module checklist (Project 40 spec)

- [x] **M1** AI Command Center UI — chat + connected tools
- [x] **M2** Intent understanding — no unnecessary tool calls
- [x] **M3** Planner — LLM plan with keyword fallback
- [x] **M4** Tool Registry — 22 tools with schemas & risk levels
- [x] **M5** MCP-ready layer — registry is the MCP-style tool interface (real MCP servers can be dropped in)
- [x] **M6** Memory — short-term chat + long-term preferences
- [x] **M7** Personal Knowledge Base — chunk → embed → vector → RAG
- [x] **M8** Email agent — search/read/summarize/draft/send + approval
- [x] **M9** Calendar agent — slots/conflicts/create/delete + approval
- [x] **M10** File agent — search/read/summarize/create
- [x] **M11** Web research — search, multi-source, citations
- [x] **M12** GitHub agent — issues/repos + create-issue approval
- [x] **M13** Task manager — priorities, "what should I work on?"
- [x] **M14** Workflow engine — multi-step pipelines with result chaining
- [x] **M15** Approval & permission system — LOW/MEDIUM/HIGH risk
- [x] **M16** Guardrails — injection filter, arg sanitization
- [x] **M17** Activity log — every event (SQLite + session.md)
- [x] **M18** Agent trace — concise action trace (no private CoT)
- [x] **MVP** — web search, file search, email, calendar + planner, memory, RAG, approvals, log, auth-lite

## 👥 Built for a 4–5 student team

| Student | Focus |
|---|---|
| A | Agent orchestration, planner, workflow engine (`agent.py`, `planner.py`) |
| B | Tools & integrations (`tools/`), MCP-style registry |
| C | Memory + Knowledge base RAG (`memory.py`, `file_tool.py` KB) |
| D | UI + trace + approval UX (`app.py`) |
| E | Guardrails, audit, testing, deployment |
