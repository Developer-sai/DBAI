"""Pydantic models and utilities for API request/response handling."""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


# ── Request models ──────────────────────────────────────────────────────────

class UserRequest(BaseModel):
    user_id: str
    thread_id: Optional[str] = None
    messages: List[Dict]
    uploaded_documents: Optional[List[str]] = None
    project_id: Optional[str] = None


class RenameRequest(BaseModel):
    new_chat_name: str


class SearchRequest(BaseModel):
    query: str
    limit: Optional[int] = 20


# ── Response models ─────────────────────────────────────────────────────────

class AgentResponse(BaseModel):
    response: str
    messages: List[Dict]
    thread_id: str
    tool_calls: Optional[List[Dict]] = None


class HistoryResponse(BaseModel):
    messages: List[Dict]
    user_id: str
    thread_id: str
    message_count: int
    chat_name: str = "New Chat"
    agent_type: str = "react"
    project_id: Optional[str] = None
    project_name: Optional[str] = None


class ThreadInfo(BaseModel):
    thread_id: str
    chat_name: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    message_count: int = 0
    last_message_preview: Optional[str] = None
    agent_type: str = "react"
    project_id: Optional[str] = None
    project_name: Optional[str] = None


class ThreadsResponse(BaseModel):
    threads: List[ThreadInfo]
    total_count: int


class MemoryStatsResponse(BaseModel):
    redis: Dict[str, Any]
    mongodb: Dict[str, Any]


class HealthCheckResponse(BaseModel):
    redis: bool
    mongodb: bool
    overall: bool


# ── Utilities ───────────────────────────────────────────────────────────────

def generate_thread_id(user_id: str) -> str:
    return f"{user_id}_{uuid.uuid4()}"


def prepare_memory_context(
    user_id: str,
    thread_id: str,
    project_id: Optional[str] = None,
    langfuse_handler=None,
) -> Dict:
    ctx: Dict[str, Any] = {
        "configurable": {
            "user_id": user_id,
            "thread_id": thread_id,
            "project_id": project_id,
        }
    }
    if langfuse_handler:
        ctx["callbacks"] = [langfuse_handler]
        ctx["metadata"] = {
            "langfuse_user_id": user_id,
            "langfuse_session_id": thread_id,
        }
    return ctx
