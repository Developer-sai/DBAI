"""State definitions for the React MCP Agent."""
from typing import Annotated, Any, Dict, List, Optional
from typing_extensions import TypedDict


def add_messages(left: List, right: List) -> List:
    """Simple message reducer – appends new messages."""
    return left + right


class AgentState(TypedDict, total=False):
    messages: Annotated[List[Dict], add_messages]
    next_steps: Optional[List[str]]
    response: Optional[str]
    tool_calls: Optional[List[Dict]]
    uploaded_documents: Optional[List[str]]


class Message:
    """Simple message wrapper compatible with both OpenAI and LangChain formats."""
    def __init__(self, type: str, content: str, **kwargs):
        self.type = type
        self.content = content
        self.role = {"human": "user", "ai": "assistant"}.get(type, type)
        for k, v in kwargs.items():
            setattr(self, k, v)
