"""Universal message accessor functions for LangChain and OpenAI message formats."""
from typing import Any, Dict, List


_ROLE_MAP = {"human": "user", "ai": "assistant", "system": "system", "tool": "tool"}


def get_message_role(msg: Any) -> str:
    if isinstance(msg, dict):
        return msg.get("role", "unknown")
    if hasattr(msg, "type"):
        return _ROLE_MAP.get(msg.type, msg.type)
    return "unknown"


def get_message_content(msg: Any) -> str:
    if isinstance(msg, dict):
        return str(msg.get("content", ""))
    if hasattr(msg, "content"):
        return str(msg.content)
    return str(msg)


def has_tool_calls(msg: Any) -> bool:
    if isinstance(msg, dict):
        return bool(msg.get("tool_calls"))
    if hasattr(msg, "tool_calls"):
        return bool(msg.tool_calls)
    return False


def get_tool_calls_safe(msg: Any) -> List:
    if isinstance(msg, dict):
        return msg.get("tool_calls") or []
    if hasattr(msg, "tool_calls"):
        return msg.tool_calls or []
    return []


def get_tool_call_id(msg: Any) -> str:
    if isinstance(msg, dict):
        return msg.get("tool_call_id", "")
    if hasattr(msg, "tool_call_id"):
        return msg.tool_call_id or ""
    return ""


def get_tool_name(msg: Any) -> str:
    if isinstance(msg, dict):
        return msg.get("name", "")
    if hasattr(msg, "name"):
        return msg.name or ""
    return ""


def convert_langgraph_messages_to_api_format(messages: List[Any]) -> List[Dict]:
    """Convert LangGraph message objects to API-compatible dict format."""
    result = []
    for msg in messages:
        role = get_message_role(msg)
        content = get_message_content(msg)
        entry: Dict[str, Any] = {"role": role, "content": content}

        tool_calls = get_tool_calls_safe(msg)
        if tool_calls:
            formatted = []
            for tc in tool_calls:
                if isinstance(tc, dict):
                    formatted.append({
                        "id": tc.get("id", ""),
                        "type": "function",
                        "function": {
                            "name": tc.get("name", ""),
                            "arguments": tc.get("args", tc.get("arguments", {})),
                        },
                    })
                else:
                    formatted.append({
                        "id": getattr(tc, "id", ""),
                        "type": "function",
                        "function": {
                            "name": getattr(tc, "name", ""),
                            "arguments": getattr(tc, "args", {}),
                        },
                    })
            entry["tool_calls"] = formatted

        tool_call_id = get_tool_call_id(msg)
        if tool_call_id:
            entry["tool_call_id"] = tool_call_id

        tool_name = get_tool_name(msg)
        if tool_name and role == "tool":
            entry["name"] = tool_name

        result.append(entry)
    return result
