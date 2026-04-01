"""MCP tool management and resource handling for the React Agent."""
import json
import logging
import os
from typing import Any, Dict, List, Tuple

logger = logging.getLogger("dbai.react.utils")

# Global tool/resource cache
_mcp_tools: List[Any] = []
_mcp_resources_text: str = ""
_mcp_initialized: bool = False


async def initialize_mcp_tools(config_path: str = "mcp.json") -> Tuple[List[Any], str]:
    """Load MCP tools from the config file. Returns (tools, resources_description)."""
    global _mcp_tools, _mcp_resources_text, _mcp_initialized

    if _mcp_initialized:
        return _mcp_tools, _mcp_resources_text

    if not os.path.exists(config_path):
        logger.warning(f"mcp.json not found at {config_path}. Running without MCP tools.")
        _mcp_initialized = True
        return [], ""

    try:
        from langchain_mcp_adapters.client import MultiServerMCPClient
        with open(config_path) as f:
            mcp_config: Dict = json.load(f)

        servers = mcp_config.get("mcpServers", {})
        if not servers:
            logger.info("No MCP servers configured.")
            _mcp_initialized = True
            return [], ""

        client = MultiServerMCPClient(servers)
        tools = await client.get_tools()
        resources = await _build_resources_text(client, servers)

        _mcp_tools = tools
        _mcp_resources_text = resources
        _mcp_initialized = True
        logger.info(f"MCP initialized: {len(tools)} tools across {len(servers)} servers.")
        return tools, resources

    except Exception as e:
        logger.warning(f"MCP initialization failed: {e}. Continuing without MCP.")
        _mcp_initialized = True
        return [], ""


async def _build_resources_text(client: Any, servers: Dict) -> str:
    """Summarize available databases/schemas for the system prompt."""
    lines = []
    for name in servers:
        try:
            resources = await client.get_resources(name)
            for r in resources:
                lines.append(f"- [{name}] {getattr(r, 'name', str(r))}: {getattr(r, 'description', '')}")
        except Exception:
            lines.append(f"- [{name}] (resource listing unavailable)")
    return "\n".join(lines)


def get_mcp_tools() -> List[Any]:
    return _mcp_tools


def get_mcp_resources_text() -> str:
    return _mcp_resources_text


def reset_mcp() -> None:
    """Force re-initialization (useful in tests)."""
    global _mcp_initialized
    _mcp_initialized = False
