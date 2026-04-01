"""Dashboard service — executes widget queries via MCP and generates charts."""
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger("dbai.dashboards.service")

WIDGET_TYPES = {"bar", "line", "pie", "area", "donut", "scatter", "kpi", "table"}


def _build_filter_clause(filters: Optional[List[Dict[str, Any]]]) -> str:
    """Convert filter list to SQL WHERE clause fragment."""
    if not filters:
        return ""
    ops_map = {
        "eq": "=", "ne": "!=", "gt": ">", "lt": "<",
        "gte": ">=", "lte": "<=", "like": "LIKE",
    }
    clauses = []
    for f in filters:
        col = f.get("column", "")
        op_key = f.get("operator", "eq")
        val = f.get("value", "")
        op = ops_map.get(op_key, "=")
        if op_key == "in":
            if isinstance(val, list):
                quoted = ", ".join(f"'{v}'" for v in val)
                clauses.append(f"{col} IN ({quoted})")
            else:
                clauses.append(f"{col} = '{val}'")
        elif isinstance(val, (int, float)):
            clauses.append(f"{col} {op} {val}")
        else:
            clauses.append(f"{col} {op} '{val}'")
    return " AND ".join(clauses)


async def execute_widget_query(
    sql_query: str,
    db_connection_id: str,
    filters: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Execute a SQL query via MCP tools and return structured results.

    Applies any provided filters by injecting a WHERE clause.
    """
    from ...react.utils import get_mcp_tools

    tools_list = get_mcp_tools()
    if not tools_list:
        return {"error": "No MCP tools loaded. Ensure MCP servers are running.", "rows": []}

    # Inject filters into WHERE clause
    query = sql_query.strip().rstrip(";")
    filter_clause = _build_filter_clause(filters)
    if filter_clause:
        if "WHERE" in query.upper():
            query = f"{query} AND {filter_clause}"
        elif "GROUP BY" in query.upper() or "ORDER BY" in query.upper() or "LIMIT" in query.upper():
            # Insert before GROUP BY / ORDER BY / LIMIT
            for keyword in ["GROUP BY", "ORDER BY", "LIMIT"]:
                idx = query.upper().find(keyword)
                if idx != -1:
                    query = f"{query[:idx]} WHERE {filter_clause} {query[idx:]}"
                    break
        else:
            query = f"{query} WHERE {filter_clause}"

    # Find the tool for the given db_connection_id
    tool = None
    for t in tools_list:
        tool_name = getattr(t, "name", "") or ""
        if db_connection_id.lower() in tool_name.lower() and "query" in tool_name.lower():
            tool = t
            break

    if not tool:
        # Fallback: try any query tool matching the prefix
        for t in tools_list:
            tool_name = getattr(t, "name", "") or ""
            if db_connection_id.lower() in tool_name.lower():
                tool = t
                break

    if not tool:
        available = [getattr(t, "name", "?") for t in tools_list]
        return {
            "error": f"No MCP tool found for db_connection_id='{db_connection_id}'. Available: {available}",
            "rows": [],
        }

    try:
        result = await tool.ainvoke({"query": query})
        raw = str(result)[:10000]

        # Try to parse as JSON if possible
        import json
        try:
            parsed = json.loads(raw) if raw.startswith("[") or raw.startswith("{") else None
        except Exception:
            parsed = None

        if parsed and isinstance(parsed, list):
            return {"rows": parsed, "query": query, "row_count": len(parsed)}
        else:
            # Return raw text result
            return {"rows": [], "raw": raw, "query": query}

    except Exception as e:
        logger.error(f"Widget query error: {e}")
        return {"error": str(e), "rows": [], "query": query}


async def generate_ai_summary(data: Dict[str, Any], widget_title: str) -> str:
    """Generate a short AI summary of widget data using the LLM."""
    try:
        from groq import Groq
        api_key = os.getenv("GROQ_API_KEY", "")
        if not api_key:
            return ""
        model = os.getenv("MODEL_NAME", "llama-3.3-70b-versatile")

        # Use a smaller fast model for summaries
        summary_model = "llama-3.1-8b-instant"

        client = Groq(api_key=api_key)
        rows = data.get("rows", [])
        if not rows:
            return ""

        # Limit data sent to LLM
        sample = rows[:20]
        prompt = (
            f"Analyze this business data for '{widget_title}' and write a 2-3 sentence summary "
            f"highlighting key trends, anomalies, or actionable insights.\n\nData:\n{sample}"
        )

        response = client.chat.completions.create(
            model=summary_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=150,
            temperature=0.3,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning(f"AI summary generation failed: {e}")
        return ""


def rows_to_chart_data(rows: List[Dict], widget_type: str, chart_config: Optional[Dict] = None) -> List[Dict]:
    """Convert SQL result rows to chart-ready data points."""
    if not rows:
        return []

    config = chart_config or {}
    label_col = config.get("label_column")
    value_col = config.get("value_column")

    if not rows:
        return []

    # Auto-detect columns: first string-like col = label, first numeric col = value
    sample = rows[0]
    str_cols = [k for k, v in sample.items() if isinstance(v, str)]
    num_cols = [k for k, v in sample.items() if isinstance(v, (int, float))]

    label_col = label_col or (str_cols[0] if str_cols else list(sample.keys())[0])
    value_col = value_col or (num_cols[0] if num_cols else list(sample.keys())[-1])

    data_points = []
    for row in rows:
        point = {
            "label": str(row.get(label_col, "")),
            "value": float(row.get(value_col, 0) or 0),
        }
        # For scatter: include x as well
        if widget_type == "scatter":
            x_cols = [k for k in num_cols if k != value_col]
            if x_cols:
                point["x"] = float(row.get(x_cols[0], 0) or 0)
        data_points.append(point)

    return data_points
