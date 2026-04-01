"""AG-UI protocol endpoint for DBAI.

Connects the LangGraph ReAct agent to any AG-UI-compatible frontend
(CopilotKit, terminal clients, etc.) via Server-Sent Events.

CopilotKit runtime flow:
  Browser → Next.js /api/copilotkit → CopilotRuntime (HttpAgent) → POST /agui → this file
"""
import json
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

logger = logging.getLogger("dbai.agui")

router = APIRouter(tags=["AG-UI"])

# Set by init_agui_agent() during startup
_agent_graph = None


def init_agui_agent(agent_graph) -> None:
    """Store the compiled LangGraph graph for use in the AG-UI endpoint."""
    global _agent_graph
    _agent_graph = agent_graph
    logger.info("AG-UI agent initialized.")


# ---------------------------------------------------------------------------
# /agui  –  AG-UI streaming endpoint
# ---------------------------------------------------------------------------

@router.post("/agui")
async def agui_endpoint(request: Request):
    """AG-UI protocol: accept RunAgentInput, stream back AG-UI events.

    The CopilotKit HttpAgent POSTs `RunAgentInput` JSON here and expects an
    SSE stream of typed AG-UI events in return.
    """
    # ── Import ag_ui (graceful error if not installed) ──────────────────────
    try:
        from ag_ui.core import (
            RunAgentInput,
            EventType,
            RunStartedEvent,
            RunFinishedEvent,
            RunErrorEvent,
            TextMessageStartEvent,
            TextMessageContentEvent,
            TextMessageEndEvent,
        )
        from ag_ui.encoder import EventEncoder
    except ImportError:
        logger.error("ag-ui-protocol package not installed. Run: pip install ag-ui-protocol")
        return JSONResponse(
            {"error": "ag-ui-protocol package not installed. Run: pip install ag-ui-protocol"},
            status_code=503,
        )

    # ── Parse request body ───────────────────────────────────────────────────
    try:
        body = await request.json()
        input_data = RunAgentInput(**body)
    except Exception as exc:
        logger.error(f"Invalid RunAgentInput: {exc}")
        return JSONResponse({"error": f"Invalid request body: {exc}"}, status_code=400)

    accept_header = request.headers.get("accept", "text/event-stream")
    encoder = EventEncoder(accept=accept_header)

    # ── Event generator  ─────────────────────────────────────────────────────
    async def event_stream():
        try:
            # 1. Signal run start
            yield encoder.encode(
                RunStartedEvent(
                    type=EventType.RUN_STARTED,
                    thread_id=input_data.thread_id,
                    run_id=input_data.run_id,
                )
            )

            # 2. Warm-up guard
            if _agent_graph is None:
                msg_id = str(uuid.uuid4())
                yield encoder.encode(
                    TextMessageStartEvent(
                        type=EventType.TEXT_MESSAGE_START,
                        message_id=msg_id,
                        role="assistant",
                    )
                )
                yield encoder.encode(
                    TextMessageContentEvent(
                        type=EventType.TEXT_MESSAGE_CONTENT,
                        message_id=msg_id,
                        delta="DBAI is warming up. Please try again in a moment.",
                    )
                )
                yield encoder.encode(
                    TextMessageEndEvent(
                        type=EventType.TEXT_MESSAGE_END,
                        message_id=msg_id,
                    )
                )
            else:
                # 3. Convert AG-UI messages → LangGraph message dicts
                messages = []
                for m in input_data.messages:
                    role = getattr(m, "role", "user") or "user"
                    content = getattr(m, "content", "") or ""
                    if role in ("user", "assistant", "system"):
                        messages.append({"role": role, "content": content})

                # 4. Build agent state + LangGraph config
                from ...agent import create_mcp_initial_state
                state = create_mcp_initial_state(messages)
                config = {
                    "configurable": {
                        "thread_id": input_data.thread_id,
                    }
                }

                # 5. Stream from LangGraph and emit AG-UI text events
                async for chunk in _agent_graph.astream(state, config=config):
                    for _node_key, node_output in chunk.items():
                        if not isinstance(node_output, dict):
                            continue

                        node_msgs = node_output.get("messages", [])
                        for raw_msg in node_msgs:
                            m_role = (
                                raw_msg.get("role")
                                if isinstance(raw_msg, dict)
                                else getattr(raw_msg, "role", "")
                            ) or ""
                            m_content = (
                                raw_msg.get("content")
                                if isinstance(raw_msg, dict)
                                else getattr(raw_msg, "content", "")
                            ) or ""

                            if m_role == "assistant" and m_content:
                                msg_id = str(uuid.uuid4())
                                yield encoder.encode(
                                    TextMessageStartEvent(
                                        type=EventType.TEXT_MESSAGE_START,
                                        message_id=msg_id,
                                        role="assistant",
                                    )
                                )
                                yield encoder.encode(
                                    TextMessageContentEvent(
                                        type=EventType.TEXT_MESSAGE_CONTENT,
                                        message_id=msg_id,
                                        delta=m_content,
                                    )
                                )
                                yield encoder.encode(
                                    TextMessageEndEvent(
                                        type=EventType.TEXT_MESSAGE_END,
                                        message_id=msg_id,
                                    )
                                )

                        # Emit tool calls as metadata (informational)
                        tool_calls = node_output.get("tool_calls", [])
                        for tc in (tool_calls or []):
                            tc_name = (
                                tc.get("name", "tool")
                                if isinstance(tc, dict)
                                else getattr(tc, "name", "tool")
                            )
                            logger.debug(f"Tool call: {tc_name}")

            # 6. Signal run finished
            yield encoder.encode(
                RunFinishedEvent(
                    type=EventType.RUN_FINISHED,
                    thread_id=input_data.thread_id,
                    run_id=input_data.run_id,
                )
            )

        except Exception as exc:
            logger.error(f"AG-UI stream error: {exc}", exc_info=True)
            try:
                yield encoder.encode(
                    RunErrorEvent(
                        type=EventType.RUN_ERROR,
                        message=str(exc),
                    )
                )
            except Exception:
                pass

    return StreamingResponse(
        event_stream(),
        media_type=encoder.get_content_type(),
    )
