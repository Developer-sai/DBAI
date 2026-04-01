# CogentAI v0.2

An advanced AI agent system that lets users query multiple databases and conduct deep research using natural language.

---

## Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| Python | 3.12+ | Required |
| Redis | 7+ | For short-term memory & checkpointing |
| MongoDB | 6+ | For persistent conversation storage |
| Node.js | 18+ | Only needed if using MySQL MCP server |

---

## Quick Start

### 1. Clone / unzip and enter the project
```bash
cd cogentAI
```

### 2. Create a virtual environment
```bash
python -m venv .venv
source .venv/bin/activate      # Linux/macOS
.venv\Scripts\activate.bat     # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
```bash
cp .env.example .env
#   OPENAI_API_KEY=sk-...
```

### 5. Start Redis and MongoDB
```bash
# macOS (Homebrew)
brew services start redis
brew services start mongodb-community

# Linux
sudo systemctl start redis
sudo systemctl start mongod

# Docker (quickest)
docker run -d -p 6379:6379 redis:7
docker run -d -p 27017:27017 mongo:6
```

### 6. Configure MCP servers (optional)
Edit `mcp.json` to add your database connection details.  
Remove or comment out servers you are not using.

### 7. Run the API
```bash
python run.py
```

The server starts on `http://localhost:7089`.

---

## API Reference

### Health
```
GET  /status           → {"status": "ok"}
GET  /memory/health    → {"redis": bool, "mongodb": bool, "overall": bool}
GET  /memory/stats     → Redis & MongoDB metrics
```

### Chat (streaming)
```
POST /chat
Content-Type: application/json

{
  "user_id":       "user123",
  "thread_id":     "user123_abc",   // optional – auto-generated if omitted
  "messages":      [{"role": "user", "content": "Show total revenue for 2024"}],
  "project_id":    "proj_abc"       // optional
}
```
Returns a **Server-Sent Events** stream:
```
data: {"thread_id": "user123_abc"}
data: {"response": "Here is the result..."}
data: {"tool_call": {"name": "query_mysql", "args": "..."}}
data: {"tool_result": {"name": "query_mysql", "content": "..."}}
data: [DONE]
```

### Thread Management
```
GET    /threads?user_id=user123&project_id=proj_abc
GET    /history?user_id=user123&thread_id=user123_abc
POST   /thread/search?user_id=user123      body: {"query": "revenue"}
POST   /conversations/{thread_id}/rename?user_id=user123   body: {"new_chat_name": "Q4 Analysis"}
DELETE /conversations/{thread_id}?user_id=user123
```

---

## Project Structure

```
cogentAI/
├── run.py                          # Entry point
├── mcp.json                        # MCP server configuration
├── .env.example                    # Environment template
├── requirements.txt
└── src/
    ├── api.py                      # FastAPI server + all endpoints
    ├── agent.py                    # Agent factory functions
    ├── react/
    │   ├── mcp_agent.py            # ReAct MCP agent (LangGraph)
    │   ├── state.py
    │   ├── prompts.py
    │   ├── configuration.py
    └── utils/
        ├── hybrid_memory.py        # Redis + MongoDB manager
        ├── mongodb_memory.py       # MongoDB CRUD
        ├── api_utils.py            # Pydantic models
        ├── chat_auto_naming.py     # LLM-powered naming
        ├── message_utils.py        # Format compatibility
        ├── project_utils.py        # File extraction
        └── agent_logger.py         # Logging
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | *required* | OpenAI API key |
| `MODEL_NAME` | `gpt-4o` | Primary LLM model |
| `API_HOST` | `0.0.0.0` | Server bind host |
| `API_PORT` | `7089` | Server port |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection |
| `CHAT_MONGODB_URL` | `mongodb://localhost:27017` | MongoDB connection |
| `CHAT_MONGODB_DATABASE` | `core` | Chat database name |
| `CHAT_MONGODB_COLLECTION` | `chat` | Chat collection name |
| `LANGFUSE_PUBLIC_KEY` | optional | Observability |
| `LANGFUSE_SECRET_KEY` | optional | Observability |

---

## Running Without Redis / MongoDB

The system degrades gracefully:
- **No Redis** → conversation state is not cached (still works, slightly slower)
- **No MongoDB** → conversations are not persisted between sessions
- **No MCP servers** → agent answers using LLM knowledge only (no live DB queries)

---

## Testing with curl

```bash
# Health check
curl http://localhost:7089/status

# Chat
curl -X POST http://localhost:7089/chat \
  -H "Content-Type: application/json" \
  -d '{"user_id":"test","messages":[{"role":"user","content":"Hello, what databases are connected?"}]}'
```

---

## Deployment (Production)

```bash
# Run with multiple workers
uvicorn src.api:app --host 0.0.0.0 --port 7089 --workers 4

# Or use the run.py script
python run.py
```

For persistent background execution:
```bash
# tmux session
tmux new -s cogentai
python run.py
# Ctrl+B then D to detach
```
