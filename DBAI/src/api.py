"""DBAI FastAPI server – REST endpoints + SSE streaming."""
import asyncio
import json
import os
from typing import AsyncGenerator, Dict, List, Optional

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .agent import (
    create_mcp_agent_graph,
    create_mcp_initial_state,
)
from .react.utils import initialize_mcp_tools
from .utils.agent_logger import agent_logger
from .utils.api_utils import (
    UserRequest, RenameRequest, SearchRequest,
    HistoryResponse, ThreadInfo, ThreadsResponse,
    MemoryStatsResponse, HealthCheckResponse,
    generate_thread_id, prepare_memory_context,
)
from .utils.chat_auto_naming import initialize_chat_auto_namer, auto_generate_chat_name
from .utils.hybrid_memory import HybridMemoryManager
from .utils.message_utils import convert_langgraph_messages_to_api_format

# ── Feature routers ───────────────────────────────────────────────────────────
from .features.whisper.api import router as whisper_router
from .features.charts.api import router as charts_router
from .features.dashboards.api import router as dashboards_router, init_dashboards_manager
from .features.causal_chain.api import router as causal_chain_router, init_causal_chain_manager
from .features.alerts.api import router as alerts_router, init_alerts_manager
from .features.alerts.scheduler import init_scheduler, start_scheduler, stop_scheduler
from .features.agui.api import router as agui_router, init_agui_agent

# ── Config ───────────────────────────────────────────────────────────────────

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
MODEL_NAME      = os.getenv("MODEL_NAME", "openai/gpt-oss-120b")
API_HOST        = os.getenv("API_HOST", "0.0.0.0")
API_PORT        = int(os.getenv("API_PORT", "7089"))
REDIS_URL       = os.getenv("REDIS_URL", "redis://localhost:6379")
MONGODB_URL     = os.getenv("CHAT_MONGODB_URL", "mongodb://localhost:27017")
MONGODB_DB      = os.getenv("CHAT_MONGODB_DATABASE", "core")
MONGODB_COL     = os.getenv("CHAT_MONGODB_COLLECTION", "chat")

# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(title="DBAI API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register feature routers
app.include_router(whisper_router)
app.include_router(charts_router)
app.include_router(dashboards_router)
app.include_router(causal_chain_router)
app.include_router(alerts_router)
app.include_router(agui_router)  # AG-UI protocol endpoint

# Globals populated at startup
memory_manager: Optional[HybridMemoryManager] = None
mcp_agent_stream = None
mcp_agent_sync   = None
langfuse_handler = None


@app.on_event("startup")
async def startup_event():
    global memory_manager, mcp_agent_stream, mcp_agent_sync, langfuse_handler

    agent_logger.info("DBAI starting up…")

    # Memory
    memory_manager = HybridMemoryManager(REDIS_URL, MONGODB_URL, MONGODB_DB, MONGODB_COL)
    await memory_manager.connect()

    # MCP tools
    mcp_config = os.path.join(os.path.dirname(__file__), "..", "mcp.json")
    if not os.path.exists(mcp_config):
        mcp_config = "mcp.json"
    await initialize_mcp_tools(mcp_config)

    # Redis checkpointer (optional)
    checkpointer = None
    try:
        from langgraph.checkpoint.redis.aio import AsyncRedisSaver
        checkpointer = AsyncRedisSaver.from_conn_info(
            host=REDIS_URL.replace("redis://", "").split(":")[0],
            port=int(REDIS_URL.split(":")[-1]) if ":" in REDIS_URL else 6379,
        )
        agent_logger.info("Redis checkpointer ready.")
    except Exception as e:
        agent_logger.warning(f"Redis checkpointer not available: {e}")

    # Agent graphs
    mcp_agent_stream  = create_mcp_agent_graph(GROQ_API_KEY, MODEL_NAME, streaming=True,  checkpointer=checkpointer)
    mcp_agent_sync    = create_mcp_agent_graph(GROQ_API_KEY, MODEL_NAME, streaming=False, checkpointer=checkpointer)

    # Chat auto-namer
    initialize_chat_auto_namer(GROQ_API_KEY)

    # Langfuse (optional)
    try:
        lf_pub  = os.getenv("LANGFUSE_PUBLIC_KEY", "")
        lf_sec  = os.getenv("LANGFUSE_SECRET_KEY", "")
        lf_host = os.getenv("LANGFUSE_HOST", "")
        if lf_pub and lf_sec:
            from langfuse.callback import CallbackHandler
            langfuse_handler = CallbackHandler(public_key=lf_pub, secret_key=lf_sec, host=lf_host)
            agent_logger.info("Langfuse observability enabled.")
    except Exception as e:
        agent_logger.warning(f"Langfuse not available: {e}")

    # ── Feature manager initialization ────────────────────────────────────────

    # Dashboards
    dash_mgr = init_dashboards_manager(MONGODB_URL, MONGODB_DB)
    await dash_mgr.connect()
    agent_logger.info("Dashboards manager ready.")

    # Causal Chain history
    init_causal_chain_manager(MONGODB_URL, MONGODB_DB)
    agent_logger.info("Causal chain manager ready.")

    # Alerts & Scheduling
    alerts_mgr = init_alerts_manager(MONGODB_URL, MONGODB_DB)
    await alerts_mgr.connect()
    agent_logger.info("Alerts manager ready.")

    scheduler = init_scheduler(alerts_mgr)
    if scheduler:
        start_scheduler()

    # AG-UI – wire compiled LangGraph graph into the /agui endpoint
    init_agui_agent(mcp_agent_stream)

    agent_logger.info("DBAI startup complete.")


@app.on_event("shutdown")
async def shutdown_event():
    stop_scheduler()
    if memory_manager:
        await memory_manager.disconnect()
    agent_logger.info("DBAI shut down.")


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _store_conversation(
    thread_id: str, user_id: str, messages: List[Dict],
    project_id: Optional[str] = None, agent_type: str = "react",
):
    if not memory_manager:
        return
    try:
        existing = await memory_manager.get_conversation(thread_id, user_id)
        chat_name = (existing or {}).get("chat_name", "New Chat")
        if chat_name == "New Chat":
            user_msgs = [m for m in messages if m.get("role") == "user"]
            if len(user_msgs) >= 1:
                chat_name = await auto_generate_chat_name(messages)
        await memory_manager.store_conversation(
            thread_id, user_id, messages, chat_name,
            project_id=project_id, agent_type=agent_type,
        )
    except Exception as e:
        agent_logger.warning(f"store_conversation error: {e}")


def _validate_thread_ownership(thread_id: str, user_id: str) -> bool:
    return thread_id.startswith(f"{user_id}_") or True  # legacy threads allowed


# ── SSE helpers ───────────────────────────────────────────────────────────────

def _sse(data: Dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


async def _stream_mcp(state: Dict, config: Dict, thread_id: str) -> AsyncGenerator[str, None]:
    yield _sse({"thread_id": thread_id})
    full_response = ""
    try:
        async for chunk in mcp_agent_stream.astream(state, config=config):
            # chunk is a dict keyed by node name
            for node_output in chunk.values():
                if not isinstance(node_output, dict):
                    continue
                msgs = node_output.get("messages", [])
                for msg in msgs:
                    role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", "")
                    if role == "assistant":
                        content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
                        if content:
                            yield _sse({"response": content})
                            full_response = content
                    if role == "tool":
                        yield _sse({"tool_result": {
                            "name": msg.get("name", "") if isinstance(msg, dict) else "",
                            "content": str(msg.get("content", ""))[:500] if isinstance(msg, dict) else "",
                        }})
                tool_calls = node_output.get("tool_calls")
                if tool_calls:
                    for tc in tool_calls:
                        yield _sse({"tool_call": {
                            "name": tc.get("name", ""),
                            "args": str(tc.get("args", ""))[:200],
                        }})
    except Exception as e:
        agent_logger.log_error_with_traceback("MCP stream error", e)
        yield _sse({"response": f"Error: {e}"})
    yield "data: [DONE]\n\n"


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/status")
async def status():
    return {"status": "ok", "message": "DBAI API is running", "version": "1.0.0"}


@app.get("/memory/stats", response_model=MemoryStatsResponse)
async def memory_stats():
    if not memory_manager:
        raise HTTPException(503, "Memory manager not ready")
    stats = await memory_manager.get_memory_stats()
    return MemoryStatsResponse(**stats)


@app.get("/memory/health", response_model=HealthCheckResponse)
async def memory_health():
    if not memory_manager:
        return HealthCheckResponse(redis=False, mongodb=False, overall=False)
    h = await memory_manager.health_check()
    return HealthCheckResponse(**h)


@app.post("/chat")
async def chat(req: UserRequest):
    if not GROQ_API_KEY:
        raise HTTPException(400, "GROQ_API_KEY not configured.")

    thread_id = req.thread_id or generate_thread_id(req.user_id)
    if not _validate_thread_ownership(thread_id, req.user_id):
        raise HTTPException(403, "Thread does not belong to this user.")

    # Load history and merge
    history: List[Dict] = []
    if memory_manager:
        conv = await memory_manager.get_conversation(thread_id, req.user_id)
        if conv:
            history = conv.get("messages", [])

    new_messages = [{"role": m.get("role", "user"), "content": m.get("content", "")}
                    for m in req.messages]
    all_messages = history + new_messages

    config = prepare_memory_context(req.user_id, thread_id, req.project_id, langfuse_handler)

    async def event_generator():
        state = create_mcp_initial_state(all_messages)
        if req.uploaded_documents:
            state["uploaded_documents"] = req.uploaded_documents
        gen = _stream_mcp(state, config, thread_id)

        final_msgs = list(all_messages)
        async for chunk in gen:
            yield chunk
            # Capture assistant response for storage
            if chunk.startswith("data: ") and not chunk.startswith("data: [DONE]"):
                try:
                    data = json.loads(chunk[6:])
                    if "response" in data and data["response"]:
                        # Update or append assistant message
                        if final_msgs and final_msgs[-1].get("role") == "assistant":
                            final_msgs[-1]["content"] += data["response"]
                        else:
                            final_msgs.append({"role": "assistant", "content": data["response"]})
                except Exception:
                    pass

        agent_type = "react"
        await _store_conversation(thread_id, req.user_id, final_msgs, req.project_id, agent_type)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/threads", response_model=ThreadsResponse)
async def list_threads(
    user_id: str = Query(...),
    project_id: Optional[str] = Query(None),
):
    if not memory_manager:
        return ThreadsResponse(threads=[], total_count=0)
    chats = await memory_manager.list_user_conversations(user_id, project_id)
    threads = [
        ThreadInfo(
            thread_id=c.thread_id,
            chat_name=c.chat_name,
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=c.message_count,
            last_message_preview=c.last_message_preview,
            agent_type=c.agent_type,
            project_id=c.project_id,
            project_name=c.project_name,
        )
        for c in chats
    ]
    return ThreadsResponse(threads=threads, total_count=len(threads))


@app.get("/history", response_model=HistoryResponse)
async def get_history(
    user_id: str = Query(...),
    thread_id: str = Query(...),
):
    if not _validate_thread_ownership(thread_id, user_id):
        raise HTTPException(403, "Thread does not belong to this user.")
    if not memory_manager:
        raise HTTPException(503, "Memory manager not ready")
    conv = await memory_manager.get_conversation(thread_id, user_id)
    if not conv:
        raise HTTPException(404, "Thread not found")
    return HistoryResponse(
        messages=conv.get("messages", []),
        user_id=user_id,
        thread_id=thread_id,
        message_count=len(conv.get("messages", [])),
        chat_name=conv.get("chat_name", "New Chat"),
        agent_type=conv.get("agent_type", "react"),
        project_id=conv.get("project_id"),
        project_name=conv.get("project_name"),
    )


@app.post("/thread/search")
async def search_threads(
    req: SearchRequest,
    user_id: str = Query(...),
):
    if not memory_manager:
        return ThreadsResponse(threads=[], total_count=0)
    results = await memory_manager.search_conversations(user_id, req.query, req.limit or 20)
    threads = [
        ThreadInfo(
            thread_id=c.thread_id,
            chat_name=c.chat_name,
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=c.message_count,
            last_message_preview=c.last_message_preview,
            agent_type=c.agent_type,
            project_id=c.project_id,
            project_name=c.project_name,
        )
        for c in results
    ]
    return ThreadsResponse(threads=threads, total_count=len(threads))


@app.post("/conversations/{thread_id}/rename")
async def rename_conversation(
    thread_id: str,
    req: RenameRequest,
    user_id: str = Query(...),
):
    if not _validate_thread_ownership(thread_id, user_id):
        raise HTTPException(403, "Thread does not belong to this user.")
    if not memory_manager:
        raise HTTPException(503, "Memory manager not ready")
    ok = await memory_manager.rename_conversation(thread_id, user_id, req.new_chat_name)
    return {"success": ok}


@app.delete("/conversations/{thread_id}")
async def delete_conversation(
    thread_id: str,
    user_id: str = Query(...),
):
    if not _validate_thread_ownership(thread_id, user_id):
        raise HTTPException(403, "Thread does not belong to this user.")
    if not memory_manager:
        raise HTTPException(503, "Memory manager not ready")
    ok = await memory_manager.delete_conversation(thread_id, user_id)
    return {"success": ok}


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.api:app", host=API_HOST, port=API_PORT, reload=False)
