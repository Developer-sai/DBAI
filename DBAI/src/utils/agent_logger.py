"""Agent logger utility for tracking state transitions, tool executions, and errors."""
import logging
import traceback
from typing import Any, Dict, Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


class AgentLogger:
    """Centralized logging for agent operations."""

    def __init__(self, name: str = "dbai"):
        self.logger = logging.getLogger(name)

    def log_state_transition(self, from_state: str, to_state: str, state: Optional[Dict] = None):
        msg_count = len(state.get("messages", [])) if state else 0
        self.logger.info(f"State: {from_state} → {to_state} | messages={msg_count}")

    def log_tool_execution(self, tool_name: str, arguments: Any, result: Any = None):
        self.logger.info(f"Tool call: {tool_name} | args={str(arguments)[:120]}")
        if result is not None:
            self.logger.info(f"Tool result: {tool_name} | {str(result)[:120]}")

    def log_model_interaction(self, model: str, prompt_tokens: int = 0, completion_tokens: int = 0):
        self.logger.info(f"LLM: {model} | prompt={prompt_tokens} completion={completion_tokens}")

    def log_error_with_traceback(self, message: str, exc: Optional[Exception] = None):
        self.logger.error(message)
        if exc:
            self.logger.error(traceback.format_exc())

    def info(self, msg: str):
        self.logger.info(msg)

    def warning(self, msg: str):
        self.logger.warning(msg)

    def debug(self, msg: str):
        self.logger.debug(msg)


agent_logger = AgentLogger()
