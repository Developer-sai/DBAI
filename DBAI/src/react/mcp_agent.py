"""React MCP Agent – ReAct loop with LangGraph."""
import json
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from .state import AgentState
from .prompts import get_system_prompt
from .utils import get_mcp_tools, get_mcp_resources_text
from ..utils.agent_logger import agent_logger
from ..utils.message_utils import has_tool_calls, get_tool_calls_safe
from ..utils.project_utils import fetch_project_data

logger = logging.getLogger("cogentai.react")


def create_mcp_agent_nodes(api_key: str, model_name: str, streaming: bool = False):
    """Return (process_input, call_model, execute_tools, should_continue) node functions."""

    async def process_input(state: AgentState) -> AgentState:
        agent_logger.log_state_transition("START", "process_input", dict(state))
        messages = state.get("messages", [])
        if not messages:
            return {**state, "messages": [], "response": "", "next_steps": None, "tool_calls": None}
        return {**state}

    async def call_model(state: AgentState, config: Optional[Dict] = None) -> AgentState:
        from langchain_groq import ChatGroq

        agent_logger.log_state_transition("process_input", "call_model", dict(state))
        config = config or {}
        cfg = config.get("configurable", {})
        user_id = cfg.get("user_id", "")
        project_id = cfg.get("project_id")

        tools = get_mcp_tools()
        resources = get_mcp_resources_text()

        # Project context injection
        project_ctx = ""
        if project_id and user_id:
            try:
                data = await fetch_project_data(user_id, project_id)
                if data:
                    project_ctx = f"Project: {data['name']}\n{data['description']}\n{data['file_text']}"
            except Exception as e:
                logger.warning(f"Project context fetch failed: {e}")

        doc_ctx = "\n".join(state.get("uploaded_documents") or [])
        system_prompt = get_system_prompt(resources, project_ctx, doc_ctx)

        llm = ChatGroq(api_key=api_key, model_name=model_name, temperature=0)
        if tools:
            llm_with_tools = llm.bind_tools(tools)
        else:
            llm_with_tools = llm

        messages = state.get("messages", [])
        full_messages = [{"role": "system", "content": system_prompt}] + messages

        try:
            response = await llm_with_tools.ainvoke(full_messages)
            agent_logger.log_model_interaction(model_name)

            # Extract tool calls
            raw_tool_calls = []
            if hasattr(response, "tool_calls") and response.tool_calls:
                for tc in response.tool_calls:
                    raw_tool_calls.append({
                        "id": tc.get("id", "") if isinstance(tc, dict) else getattr(tc, "id", ""),
                        "name": tc.get("name", "") if isinstance(tc, dict) else getattr(tc, "name", ""),
                        "args": tc.get("args", {}) if isinstance(tc, dict) else getattr(tc, "args", {}),
                    })

            content = response.content if hasattr(response, "content") else str(response)
            new_msg: Dict[str, Any] = {"role": "assistant", "content": content}
            if raw_tool_calls:
                new_msg["tool_calls"] = [
                    {"id": tc["id"], "type": "function",
                     "function": {"name": tc["name"], "arguments": json.dumps(tc["args"])}}
                    for tc in raw_tool_calls
                ]

            next_steps = ["execute_tools"] if raw_tool_calls else ["end"]
            return {
                **state,
                "messages": messages + [new_msg],
                "response": content,
                "next_steps": next_steps,
                "tool_calls": raw_tool_calls or None,
            }
        except Exception as e:
            agent_logger.log_error_with_traceback("call_model error", e)
            error_msg = {"role": "assistant", "content": f"I encountered an error: {e}"}
            return {**state, "messages": messages + [error_msg], "response": str(e), "next_steps": ["end"]}

    async def execute_tools(state: AgentState) -> AgentState:
        agent_logger.log_state_transition("call_model", "execute_tools", dict(state))
        tools = get_mcp_tools()
        tool_map = {t.name: t for t in tools}
        tool_calls = state.get("tool_calls") or []
        messages = list(state.get("messages", []))

        for tc in tool_calls:
            tool_name = tc.get("name", "")
            args = tc.get("args", {})
            tool_id = tc.get("id", "")
            agent_logger.log_tool_execution(tool_name, args)
            try:
                tool = tool_map.get(tool_name)
                if tool:
                    result = await tool.ainvoke(args)
                else:
                    result = f"Tool '{tool_name}' not found."
                result_str = json.dumps(result) if not isinstance(result, str) else result
            except Exception as e:
                result_str = f"Tool error: {e}"
                agent_logger.log_error_with_traceback(f"Tool {tool_name} failed", e)

            messages.append({
                "role": "tool",
                "tool_call_id": tool_id,
                "name": tool_name,
                "content": result_str,
            })

        return {**state, "messages": messages, "tool_calls": None, "next_steps": ["call_model"]}

    def should_continue(state: AgentState) -> str:
        next_steps = state.get("next_steps") or []
        if "execute_tools" in next_steps:
            return "execute_tools"
        if "call_model" in next_steps:
            return "call_model"
        return "end"

    return process_input, call_model, execute_tools, should_continue


def create_mcp_agent_builder(api_key: str, model_name: str, streaming: bool = False):
    """Build and return a compiled LangGraph StateGraph for the MCP agent."""
    from langgraph.graph import StateGraph, END

    process_input, call_model, execute_tools, should_continue = create_mcp_agent_nodes(
        api_key, model_name, streaming
    )

    builder = StateGraph(AgentState)
    builder.add_node("process_input", process_input)
    builder.add_node("call_model", call_model)
    builder.add_node("execute_tools", execute_tools)

    builder.set_entry_point("process_input")
    builder.add_edge("process_input", "call_model")
    builder.add_conditional_edges(
        "call_model",
        should_continue,
        {"execute_tools": "execute_tools", "call_model": "call_model", "end": END},
    )
    builder.add_edge("execute_tools", "call_model")

    return builder


# Alias
mcp_agent_builder = create_mcp_agent_builder
