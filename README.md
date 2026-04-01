<div align="center">

# DBAI — AI Database Intelligence Platform

**Turn your databases into a conversational data analyst.  
Ask questions in plain English, get insights in seconds.**

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Frontend-Next.js%2015-black?logo=next.js)](https://nextjs.org)
[![LangGraph](https://img.shields.io/badge/Agent-LangGraph-FF6B35)](https://langchain-ai.github.io/langgraph/)
[![CopilotKit](https://img.shields.io/badge/AI%20UI-CopilotKit-6366f1)](https://copilotkit.ai)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## What is DBAI?

DBAI is an open-source, full-stack AI platform that puts a natural-language interface in front of any database. It connects to your existing databases — MySQL, PostgreSQL, Oracle, SQLite, and more — via the **Model Context Protocol (MCP)** and lets anyone on your team ask data questions, build live dashboards, set up KPI alerts, and perform deep root-cause analysis, all without writing a single line of SQL.

> **For analysts**: Chat with your data the same way you chat with a colleague.  
> **For engineers**: A production-ready FastAPI + LangGraph backend with streaming, memory, and multi-DB orchestration.  
> **For business leaders**: Instant answers, proactive alerts, and self-service dashboards — no BI team required.

---

## Business Value

| Pain Point | DBAI Solution |
|---|---|
| Data teams bottlenecked with ad-hoc SQL requests | Self-service natural language chat — anyone can query data instantly |
| Dashboards go stale; nobody updates them | AI-generated dashboards refresh on demand via live SQL |
| Root cause analysis takes days of manual investigation | 4-step automated Causal Chain analysis delivers answers in seconds |
| KPI anomalies discovered too late | Real-time SQL-powered alerts with live push notifications |
| Reports built by copying data into spreadsheets | Scheduled automated reports delivered on cron timelines |
| Knowledge locked in PDFs and docs | Upload project documents; the AI reads and reasons over them |
| Voice accessibility gap for data | Say your question aloud — Whisper transcribes and queries for you |

---

## Feature Overview

### 💬 AI Chat (Ask DBAI)
Conversational interface powered by LangGraph + Groq LLM. Ask questions like *"What were the top 5 products by revenue last quarter?"* and get a streaming answer with full database tool-call transparency. Supports voice input via Groq Whisper.

### 📊 AI Dashboards
Create and manage multi-widget dashboards backed by live SQL. Each widget (bar, line, pie, area, donut, scatter, KPI card, table) runs its own query against any connected database. The AI generates both a JSON data structure for interactive frontend rendering and a base64 PNG for reporting. Dashboards support cross-widget filters and AI-generated summaries.

### 🔍 Causal Chain Analysis
A structured 4-step LLM pipeline for root cause analysis:
1. **Root Cause Identification** — Why did this KPI change?
2. **Correlation Analysis** — What other metrics moved with it?
3. **Time-Series Decomposition** — What trend, seasonality, or anomaly is present?
4. **Segment Analysis** — Which customer, product, or region segment drives the change?

### 🚨 Smart Alerts
Define threshold-based alerts using SQL queries. The APScheduler polling engine checks KPIs on a schedule and pushes real-time notifications via Server-Sent Events (SSE) to any subscribed user. Operators supported: `>`, `<`, `>=`, `<=`, `=`, `!=`.

### 📅 Scheduled Reports
Set up cron-based automated reports with a 5-part cron expression. Reports run queries, format results, and can be delivered on any schedule — from every minute to monthly.

### 📁 Projects & Knowledge Base
Organise work into projects. Upload PDFs, DOCX, CSV files. The AI ingests the content and injects it into the agent context so every answer stays grounded in your business documents.

### 🎙️ Voice Input (Whisper)
Record your question directly in the browser. Audio is sent to Groq's `whisper-large-v3` model for transcription and the resulting text is automatically submitted to the chat.

### 🔌 Multi-Database Connectivity (MCP)
One config file (`mcp.json`) wires up any number of databases via the **Model Context Protocol**. No code changes needed — just add a new server entry. Supported out of the box: MySQL, PostgreSQL, Oracle, SQLite, Filesystem. Additional integrations: Shopify, Google Analytics, HubSpot, Amazon Seller Central, Firebase, Slack, and more.

### 🤖 AG-UI Protocol
The backend implements the open **AG-UI** event-based streaming protocol, making the LangGraph agent natively compatible with CopilotKit frontends and any other AG-UI consumer.

---

## System Architecture

```
Browser (port 3000)
  └─→ Next.js 15  (CopilotKit / AG-UI frontend)
        └─→ /api/copilotkit  (Next.js route handler)
              └─→ CopilotRuntime  →  HttpAgent
                    └─→ FastAPI Backend (port 7089)
                          ├─ POST  /agui                 ← AG-UI streaming (LangGraph)
                          ├─ POST  /chat                 ← SSE streaming chat
                          ├─ POST  /transcribe           ← Groq Whisper voice
                          ├─ POST  /charts/generate      ← Chart data + PNG
                          ├─ CRUD  /dashboards/**        ← Dashboard management
                          ├─ POST  /causal-chain/analyze ← Root cause analysis
                          ├─ CRUD  /alerts/**            ← Alert management
                          ├─ SSE   /alerts/stream        ← Live alert push
                          └─ MCP Client Layer
                                ├─ MySQL MCP Server
                                ├─ PostgreSQL MCP Server
                                ├─ Oracle MCP Server
                                ├─ SQLite MCP Server
                                └─ Filesystem MCP Server
```

**Memory Layer**

```
Agent Memory
  ├─ Redis (Short-Term)    ← Active session cache, fast reads
  └─ MongoDB (Long-Term)   ← Persistent conversation history, metadata
```

---

## Tech Stack

### Backend
| Layer | Technology |
|---|---|
| API Framework | FastAPI + Uvicorn |
| Agent Runtime | LangGraph (ReAct) |
| LLM Provider | Groq (`llama-3.3-70b-versatile`) |
| Speech-to-Text | Groq Whisper (`whisper-large-v3`) |
| DB Connectivity | MCP (Model Context Protocol) via `langchain-mcp-adapters` |
| Agent↔UI Protocol | AG-UI Protocol (`ag-ui-protocol`) |
| Short-Term Memory | Redis (`langgraph-checkpoint-redis`) |
| Long-Term Memory | MongoDB (`motor` async driver) |
| Scheduling | APScheduler |
| Chart Rendering | Matplotlib + NumPy |
| Document Parsing | PyMuPDF, pypdf, python-docx |
| Observability | Langfuse |

### Frontend
| Layer | Technology |
|---|---|
| Framework | Next.js 15 (App Router) |
| AI UI Components | CopilotKit (`@copilotkit/react-core`, `@copilotkit/react-ui`) |
| AG-UI Client | `@ag-ui/client` |
| Charts | Recharts |
| Dashboard Layout | react-grid-layout |
| Styling | Tailwind CSS + Framer Motion |
| HTTP Client | Axios |
| Language | TypeScript |

---

## Project Structure

```
DBAI/
├── DBAI/                        # Python backend
│   ├── run.py                   # Entry point (uvicorn)
│   ├── requirements.txt
│   ├── mcp.json                 # MCP server configuration
│   └── src/
│       ├── agent.py             # LangGraph agent factory
│       ├── api.py               # FastAPI app & routes
│       ├── react/               # ReAct agent internals
│       │   ├── mcp_agent.py     # Agent builder
│       │   ├── prompts.py       # System prompt templates
│       │   ├── state.py         # LangGraph state schema
│       │   ├── configuration.py # Runtime config
│       │   └── utils.py         # MCP tool loader
│       ├── features/
│       │   ├── agui/            # AG-UI streaming endpoint
│       │   ├── alerts/          # KPI alerts + APScheduler + SSE
│       │   ├── causal_chain/    # 4-step root cause analysis
│       │   ├── charts/          # Chart generation (Matplotlib)
│       │   ├── dashboards/      # Dashboard CRUD + widget execution
│       │   └── whisper/         # Audio transcription endpoint
│       └── utils/
│           ├── hybrid_memory.py # Redis + MongoDB memory manager
│           ├── mongodb_memory.py
│           ├── agent_logger.py
│           ├── api_utils.py
│           ├── chat_auto_naming.py
│           ├── message_utils.py
│           └── project_utils.py
└── frontend/                    # Next.js frontend
    ├── app/
    │   ├── chat/                # AI Chat page
    │   ├── dashboards/          # Dashboard list + detail pages
    │   ├── alerts/              # Alert management page
    │   ├── causal-chain/        # Root cause analysis page
    │   ├── projects/            # Project / knowledge base page
    │   └── api/copilotkit/      # CopilotKit route handler
    ├── components/
    │   └── Sidebar.tsx
    └── lib/
        ├── api.ts               # Backend API client
        └── sse.ts               # SSE streaming utility
```

---

## Quick Start

### Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | 3.12+ | Backend runtime |
| Node.js | 18+ | Frontend + MCP servers |
| Redis | 7+ | Session cache & checkpointing |
| MongoDB | 6+ | Persistent conversation storage |

### 1. Clone the repository

```bash
git clone https://github.com/Developer-sai/DBAI.git
cd DBAI
```

### 2. Backend setup

```bash
cd DBAI
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows
.venv\Scripts\activate.bat

pip install -r requirements.txt
```

Create a `.env` file in the `DBAI/` folder:

```env
GROQ_API_KEY=gsk_your_key_here
MODEL_NAME=llama-3.3-70b-versatile
CAUSAL_CHAIN_MODEL=llama-3.3-70b-versatile
API_HOST=0.0.0.0
API_PORT=7089
REDIS_URL=redis://localhost:6379
CHAT_MONGODB_URL=mongodb://localhost:27017
CHAT_MONGODB_DATABASE=core
CHAT_MONGODB_COLLECTION=chat
```

Start Redis and MongoDB (Docker quickstart):

```bash
docker run -d -p 6379:6379 redis:7
docker run -d -p 27017:27017 mongo:6
```

Configure your database connections in `DBAI/mcp.json` (see [MCP Configuration](#mcp-configuration)).

Start the backend:

```bash
python run.py
```

Backend is live at **http://localhost:7089**

### 3. Frontend setup

```bash
cd frontend
npm install
```

Create `frontend/.env.local`:

```env
DBAI_API_URL=http://localhost:7089
DBAI_AGUI_URL=http://localhost:7089/agui
NEXT_PUBLIC_DBAI_API_URL=http://localhost:7089
```

Start the frontend:

```bash
npm run dev
```

Open **http://localhost:3000**

---

## MCP Configuration

Edit `DBAI/mcp.json` to connect your databases. Each entry is an independent MCP server process:

```jsonc
{
  "mcpServers": {
    "mysql": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-mysql"],
      "env": {
        "MYSQL_HOST": "localhost",
        "MYSQL_PORT": "3306",
        "MYSQL_USER": "root",
        "MYSQL_PASSWORD": "password",
        "MYSQL_DATABASE": "your_database"
      }
    },
    "postgresql": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-postgres"],
      "env": {
        "POSTGRES_CONNECTION_STRING": "postgresql://user:password@localhost:5432/mydb"
      }
    },
    "sqlite": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-sqlite", "--db-path", "/data/local.db"],
      "env": {}
    }
  }
}
```

**Supported MCP servers out of the box:**
- `@modelcontextprotocol/server-mysql` — MySQL
- `@modelcontextprotocol/server-postgres` — PostgreSQL
- `mcp_oracle` (Python) — Oracle DB
- `@modelcontextprotocol/server-sqlite` — SQLite
- `@modelcontextprotocol/server-filesystem` — Local files

**Additional integrations (via REST API MCP adapters):**
Shopify, Google Analytics, HubSpot, Amazon Seller Central, Firebase, Slack, Tally, and more — configure credentials in `.env`.

---

## Environment Variables Reference

### Backend (`DBAI/.env`)

| Variable | Description | Default |
|---|---|---|
| `GROQ_API_KEY` | Groq API key — LLM and Whisper | **required** |
| `MODEL_NAME` | Primary LLM model | `llama-3.3-70b-versatile` |
| `CAUSAL_CHAIN_MODEL` | Model for causal chain analysis | `llama-3.3-70b-versatile` |
| `API_HOST` | Uvicorn bind host | `0.0.0.0` |
| `API_PORT` | Uvicorn port | `7089` |
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379` |
| `CHAT_MONGODB_URL` | MongoDB connection string | `mongodb://localhost:27017` |
| `CHAT_MONGODB_DATABASE` | MongoDB database name | `core` |
| `CHAT_MONGODB_COLLECTION` | Chat messages collection | `chat` |

### Frontend (`frontend/.env.local`)

| Variable | Description | Default |
|---|---|---|
| `DBAI_API_URL` | Backend URL (server-side Next.js) | `http://localhost:7089` |
| `DBAI_AGUI_URL` | AG-UI streaming endpoint | `http://localhost:7089/agui` |
| `NEXT_PUBLIC_DBAI_API_URL` | Backend URL (browser-side) | `http://localhost:7089` |

---

## API Reference

### Health
```
GET  /status           → {"status": "ok"}
GET  /memory/health    → {"redis": bool, "mongodb": bool, "overall": bool}
GET  /memory/stats     → Redis & MongoDB metrics
```

### Chat (SSE Streaming)
```
POST /chat
{
  "user_id":    "user123",
  "thread_id":  "user123_abc",
  "messages":   [{"role": "user", "content": "Show revenue by region"}],
  "project_id": "proj_abc"
}
```
Returns Server-Sent Events: `thread_id`, `response`, `tool_call`, `tool_result`, `[DONE]`

### AG-UI Streaming
```
POST /agui
```
Implements the open AG-UI event protocol. Consumed by CopilotKit `HttpAgent`.

### Voice Transcription
```
POST /transcribe
Content-Type: multipart/form-data
file: <audio file>  (mp3, wav, webm, m4a, ogg)
language: "en"      (optional)
```

### Charts
```
POST /charts/generate
{
  "chart_type": "bar",       // bar | line | pie | area | donut | scatter
  "data":       [...],
  "config":     {"title": "Revenue by Month", "x_label": "Month", "y_label": "$"}
}
```

### Dashboards
```
GET    /dashboards/
POST   /dashboards/
GET    /dashboards/{id}
PUT    /dashboards/{id}
DELETE /dashboards/{id}
POST   /dashboards/{id}/widget/{widget_id}/query
```

### Causal Chain Analysis
```
POST /causal-chain/analyze
{
  "kpi_name":   "revenue",
  "data_source": "postgresql",
  "time_range": {"start": "2024-01-01", "end": "2024-03-31", "column": "date"},
  "dimensions": ["region", "product_category"]
}
```

### Alerts
```
GET    /alerts/
POST   /alerts/
DELETE /alerts/{id}
GET    /alerts/stream?user_id=user123   ← SSE live alert feed
```

---

## How the Agent Works

```
User Message
     │
     ▼
System Prompt Builder
  ├─ Base ReAct instructions
  ├─ Available MCP databases
  ├─ Project context
  └─ Uploaded document summaries
     │
     ▼
LangGraph ReAct Loop
  ├─ Think: plan the query strategy
  ├─ Tool: call MCP database tool
  ├─ Observe: parse query results
  └─ Respond: generate business insight
     │
     ▼
Streaming Response (SSE / AG-UI events)
     │
     ▼
Hybrid Memory
  ├─ Redis: cache for active session
  └─ MongoDB: persist for future sessions
```

---

## Security Notes

- API keys are stored in `.env` files — never commit these to source control
- MCP server processes run locally with direct DB credentials — restrict network access
- The Whisper endpoint validates file MIME types and extensions before processing
- SQL queries are executed via MCP tool boundaries — direct SQL injection into the orchestrator is not possible; validate data at the MCP server level for production use

---

## Roadmap

- [ ] Multi-tenant authentication (OAuth2 / API key per user)
- [ ] Export dashboards to PDF / PNG
- [ ] Slack & Teams alert notifications
- [ ] Embedded chart sharing (public links)
- [ ] Streaming chart updates (WebSocket)
- [ ] Fine-tuned SQL generation model
- [ ] Vector-based semantic search over document knowledge base

---

## Contributing

1. Fork the repo
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m 'feat: add my feature'`
4. Push: `git push origin feature/my-feature`
5. Open a Pull Request

---

## License

MIT © DBAI Contributors

---

<div align="center">
Built with LangGraph · Groq · FastAPI · Next.js · CopilotKit · MCP
</div>
