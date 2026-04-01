"""Main agent factory – creates MCP and Deep Research graphs."""
import logging
from typing import Dict, List, Optional

from .react.mcp_agent import create_mcp_agent_builder, mcp_agent_builder
from .react.state import Message
from .utils.agent_logger import agent_logger

logger = logging.getLogger("cogentai.agent")

_ROLE_MAP = {"human": "user", "ai": "assistant", "system": "system", "tool": "tool"}


def _normalise_message(msg) -> Dict:
    """Convert any message format to OpenAI-style dict."""
    if isinstance(msg, dict):
        return msg
    if hasattr(msg, "type"):
        return {"role": _ROLE_MAP.get(msg.type, msg.type), "content": str(msg.content)}
    if hasattr(msg, "role"):
        return {"role": msg.role, "content": str(msg.content)}
    return {"role": "user", "content": str(msg)}


def create_mcp_agent_graph(
    api_key: str,
    model_name: str,
    streaming: bool = False,
    checkpointer=None,
):
    """Create and compile a LangGraph MCP agent."""
    agent_logger.info(f"Creating MCP agent | model={model_name} streaming={streaming}")
    builder = create_mcp_agent_builder(api_key, model_name, streaming)
    graph = builder.compile(checkpointer=checkpointer)
    agent_logger.info("MCP agent compiled.")
    return graph





def create_mcp_initial_state(messages: List) -> Dict:
    """Convert API messages to MCP agent state format."""
    normalised = [_normalise_message(m) for m in messages]
    return {
        "messages": normalised,
        "next_steps": None,
        "response": "",
        "tool_calls": None,
    }



