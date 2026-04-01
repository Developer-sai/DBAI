"""Alert evaluation service — checks thresholds and fires events."""
import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger("dbai.alerts.service")

# In-memory SSE subscriber queues: user_id → list of asyncio.Queue
_sse_subscribers: Dict[str, List[asyncio.Queue]] = {}


def subscribe_user(user_id: str) -> asyncio.Queue:
    """Add an SSE subscriber queue for a user. Returns the queue."""
    q: asyncio.Queue = asyncio.Queue(maxsize=100)
    _sse_subscribers.setdefault(user_id, []).append(q)
    return q


def unsubscribe_user(user_id: str, q: asyncio.Queue):
    """Remove an SSE subscriber queue."""
    if user_id in _sse_subscribers:
        try:
            _sse_subscribers[user_id].remove(q)
        except ValueError:
            pass


async def _push_event_to_subscribers(user_id: str, event: Dict[str, Any]):
    """Push an alert event to all active SSE subscribers for a user."""
    for q in list(_sse_subscribers.get(user_id, [])):
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass


def _evaluate_threshold(value: float, threshold: float, operator: str) -> bool:
    """Evaluate whether the value breaches the threshold."""
    ops = {
        "gt": value > threshold,
        "lt": value < threshold,
        "gte": value >= threshold,
        "lte": value <= threshold,
        "eq": value == threshold,
        "ne": value != threshold,
    }
    return ops.get(operator, False)


async def _run_alert_query(kpi_query: str, db_connection_id: str) -> Optional[float]:
    """Execute the alert query via MCP and return the scalar result."""
    try:
        from ...react.utils import get_mcp_tools

        tools_list = get_mcp_tools()
        if not tools_list:
            return None

        tool = None
        for t in tools_list:
            name = getattr(t, "name", "") or ""
            if db_connection_id.lower() in name.lower() and "query" in name.lower():
                tool = t
                break
        if not tool and tools_list:
            tool = tools_list[0]
        if not tool:
            return None

        result = await tool.ainvoke({"query": kpi_query})
        raw = str(result)

        # Try to parse a scalar number from the result
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list) and parsed:
                first_row = parsed[0]
                if isinstance(first_row, dict):
                    val = list(first_row.values())[0]
                    return float(val)
                return float(first_row)
            elif isinstance(parsed, (int, float)):
                return float(parsed)
        except Exception:
            pass

        # Fallback: extract first number from raw string
        import re
        nums = re.findall(r"[-+]?\d*\.?\d+", raw)
        if nums:
            return float(nums[0])

        return None
    except Exception as e:
        logger.warning(f"Alert query execution error: {e}")
        return None


async def evaluate_alert(alert: Dict[str, Any], db_manager) -> Optional[Dict]:
    """
    Evaluate a single alert. If threshold is breached, create an event,
    store it in MongoDB, and push to SSE subscribers.

    Returns the AlertEvent dict if triggered, else None.
    """
    alert_id = alert.get("id", "")
    user_id = alert.get("user_id", "")
    kpi_query = alert.get("kpi_query", "")
    db_connection_id = alert.get("db_connection_id", "")
    threshold = float(alert.get("threshold", 0))
    operator = alert.get("operator", "gt")
    name = alert.get("name", "Alert")

    value = await _run_alert_query(kpi_query, db_connection_id)

    # Update last_checked_at and last_value
    await db_manager.update_alert(alert_id, user_id, {
        "last_checked_at": datetime.utcnow(),
        "last_value": value,
    })

    if value is None:
        logger.debug(f"Alert {alert_id}: query returned no value.")
        return None

    if _evaluate_threshold(value, threshold, operator):
        op_labels = {
            "gt": "exceeded", "lt": "dropped below", "gte": "reached or exceeded",
            "lte": "dropped to or below", "eq": "equals", "ne": "changed from",
        }
        op_label = op_labels.get(operator, "triggered")
        message = f"'{name}' has {op_label} threshold {threshold}. Current value: {value:,.2f}"

        import uuid
        event_doc = {
            "id": str(uuid.uuid4()),
            "alert_id": alert_id,
            "user_id": user_id,
            "alert_name": name,
            "triggered_at": datetime.utcnow(),
            "current_value": value,
            "threshold": threshold,
            "operator": operator,
            "message": message,
            "is_read": False,
        }

        await db_manager.create_event(event_doc)
        await _push_event_to_subscribers(user_id, event_doc)

        logger.info(f"Alert TRIGGERED: {name} | value={value} {operator} threshold={threshold}")
        return event_doc

    return None


async def run_all_alert_checks(db_manager):
    """Run evaluation for all active alerts. Called by the scheduler."""
    alerts = await db_manager.list_active_alerts()
    logger.info(f"Running alert checks for {len(alerts)} active alerts.")
    for alert in alerts:
        try:
            await evaluate_alert(alert, db_manager)
        except Exception as e:
            logger.error(f"Error evaluating alert {alert.get('id')}: {e}")
