"""AI Dashboards REST API endpoints."""
import logging
import os
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query

from .models import (
    AddWidgetRequest, CreateDashboardRequest,
    Dashboard, DashboardSummary, DashboardsListResponse,
    RefreshWidgetRequest, SQLExecuteRequest, UpdateDashboardRequest,
    UpdateWidgetRequest, Widget,
)
from .mongodb import DashboardsMongoManager
from .service import execute_widget_query, generate_ai_summary, rows_to_chart_data, WIDGET_TYPES
from ..charts.service import generate_chart, CHART_TYPES

logger = logging.getLogger("dbai.dashboards")

router = APIRouter(prefix="/dashboards", tags=["dashboards"])

# Module-level manager — initialized from api.py startup
_db_manager: Optional[DashboardsMongoManager] = None


def init_dashboards_manager(mongodb_url: str, mongodb_db: str):
    global _db_manager
    _db_manager = DashboardsMongoManager(mongodb_url, mongodb_db)
    return _db_manager


def get_manager() -> DashboardsMongoManager:
    if _db_manager is None:
        raise HTTPException(status_code=503, detail="Dashboards manager not initialized.")
    return _db_manager


# ── Dashboard CRUD ────────────────────────────────────────────────────────────

@router.post("", response_model=Dashboard, status_code=201)
async def create_dashboard(req: CreateDashboardRequest, user_id: str = Query(...)):
    mgr = get_manager()
    dashboard = Dashboard(
        user_id=user_id,
        name=req.name,
        description=req.description,
        filters=req.filters,
    )
    doc = dashboard.model_dump()
    # Convert datetimes to native for MongoDB
    doc["created_at"] = dashboard.created_at
    doc["updated_at"] = dashboard.updated_at
    ok = await mgr.create_dashboard(doc)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to create dashboard.")
    return dashboard


@router.get("", response_model=DashboardsListResponse)
async def list_dashboards(user_id: str = Query(...)):
    mgr = get_manager()
    docs = await mgr.list_dashboards(user_id)
    summaries = [
        DashboardSummary(
            id=d["id"],
            name=d.get("name", "Untitled"),
            description=d.get("description"),
            widget_count=len(d.get("widgets", [])),
            created_at=d.get("created_at", datetime.utcnow()),
            updated_at=d.get("updated_at", datetime.utcnow()),
        )
        for d in docs
    ]
    return DashboardsListResponse(dashboards=summaries, total_count=len(summaries))


@router.get("/{dashboard_id}", response_model=Dashboard)
async def get_dashboard(dashboard_id: str, user_id: str = Query(...)):
    mgr = get_manager()
    doc = await mgr.get_dashboard(dashboard_id, user_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    return Dashboard(**doc)


@router.put("/{dashboard_id}", response_model=Dashboard)
async def update_dashboard(
    dashboard_id: str, req: UpdateDashboardRequest, user_id: str = Query(...)
):
    mgr = get_manager()
    updates = req.model_dump(exclude_none=True)
    ok = await mgr.update_dashboard(dashboard_id, user_id, updates)
    if not ok:
        raise HTTPException(status_code=404, detail="Dashboard not found or no changes made.")
    doc = await mgr.get_dashboard(dashboard_id, user_id)
    return Dashboard(**doc)


@router.delete("/{dashboard_id}")
async def delete_dashboard(dashboard_id: str, user_id: str = Query(...)):
    mgr = get_manager()
    ok = await mgr.delete_dashboard(dashboard_id, user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    return {"success": True}


# ── Widget CRUD ───────────────────────────────────────────────────────────────

@router.post("/{dashboard_id}/widgets", response_model=Widget, status_code=201)
async def add_widget(dashboard_id: str, req: AddWidgetRequest, user_id: str = Query(...)):
    mgr = get_manager()

    # Validate dashboard exists
    doc = await mgr.get_dashboard(dashboard_id, user_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Dashboard not found.")

    if req.type not in WIDGET_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported widget type '{req.type}'. Choose from: {', '.join(sorted(WIDGET_TYPES))}",
        )

    widget = Widget(
        type=req.type,
        title=req.title,
        sql_query=req.sql_query,
        db_connection_id=req.db_connection_id,
        chart_config=req.chart_config,
        position=req.position or Widget.__fields__["position"].default_factory(),
        filters=req.filters,
    )
    ok = await mgr.add_widget(dashboard_id, user_id, widget.model_dump())
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to add widget.")
    return widget


@router.put("/{dashboard_id}/widgets/{widget_id}", response_model=Widget)
async def update_widget(
    dashboard_id: str, widget_id: str, req: UpdateWidgetRequest, user_id: str = Query(...)
):
    mgr = get_manager()
    current = await mgr.get_widget(dashboard_id, user_id, widget_id)
    if not current:
        raise HTTPException(status_code=404, detail="Widget not found.")

    updates = {k: v for k, v in req.model_dump(exclude_none=True).items()}
    if "position" in updates:
        updates["position"] = updates["position"].model_dump() if hasattr(updates["position"], "model_dump") else updates["position"]
    if "filters" in updates and updates["filters"]:
        updates["filters"] = [f.model_dump() if hasattr(f, "model_dump") else f for f in updates["filters"]]

    ok = await mgr.update_widget(dashboard_id, user_id, widget_id, updates)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to update widget.")

    refreshed = await mgr.get_widget(dashboard_id, user_id, widget_id)
    return Widget(**refreshed)


@router.delete("/{dashboard_id}/widgets/{widget_id}")
async def remove_widget(dashboard_id: str, widget_id: str, user_id: str = Query(...)):
    mgr = get_manager()
    ok = await mgr.remove_widget(dashboard_id, user_id, widget_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Widget not found.")
    return {"success": True}


# ── Widget data refresh ───────────────────────────────────────────────────────

@router.post("/{dashboard_id}/widgets/{widget_id}/refresh")
async def refresh_widget(
    dashboard_id: str,
    widget_id: str,
    req: RefreshWidgetRequest,
    user_id: str = Query(...),
    generate_image: bool = Query(False, description="Also generate a chart PNG"),
):
    """
    Execute the widget's SQL query via MCP and return data + optional chart.

    Returns:
        rows: raw query result rows
        json_data: chart-ready data (labels + values)
        image_base64: base64 PNG (if generate_image=True and widget is a chart type)
        ai_summary: short LLM-generated insight
    """
    mgr = get_manager()
    widget_doc = await mgr.get_widget(dashboard_id, user_id, widget_id)
    if not widget_doc:
        raise HTTPException(status_code=404, detail="Widget not found.")

    widget = Widget(**widget_doc)

    if not widget.sql_query:
        raise HTTPException(status_code=400, detail="Widget has no SQL query configured.")
    if not widget.db_connection_id:
        raise HTTPException(status_code=400, detail="Widget has no db_connection_id configured.")

    # Merge widget filters with request-level overrides
    effective_filters = widget.filters or []
    if req.filters:
        effective_filters = req.filters  # Override completely

    filter_dicts = [f.model_dump() if hasattr(f, "model_dump") else f for f in effective_filters]

    # Execute query
    query_result = await execute_widget_query(
        widget.sql_query, widget.db_connection_id, filter_dicts or None
    )

    if "error" in query_result:
        raise HTTPException(status_code=502, detail=query_result["error"])

    rows = query_result.get("rows", [])
    chart_data = rows_to_chart_data(rows, widget.type, widget.chart_config)

    # Generate AI summary
    ai_summary = await generate_ai_summary({"rows": rows}, widget.title)

    # Generate chart image if requested
    image_base64 = None
    json_data = None
    if widget.type in CHART_TYPES and chart_data:
        try:
            config = dict(widget.chart_config or {})
            config.setdefault("title", widget.title)
            chart_result = generate_chart(widget.type, chart_data, config)
            json_data = chart_result["json_data"]
            if generate_image:
                image_base64 = chart_result["image_base64"]
        except Exception as e:
            logger.warning(f"Chart generation failed for widget {widget_id}: {e}")

    # Update last_data in DB
    widget_updates: Dict[str, Any] = {
        "last_data": {"rows": rows[:100], "chart_data": chart_data},
        "last_refreshed_at": datetime.utcnow(),
        "ai_summary": ai_summary,
    }
    await mgr.update_widget(dashboard_id, user_id, widget_id, widget_updates)

    response: Dict[str, Any] = {
        "widget_id": widget_id,
        "row_count": len(rows),
        "rows": rows[:200],
        "chart_data": chart_data,
        "ai_summary": ai_summary,
    }
    if json_data:
        response["json_data"] = json_data
    if image_base64:
        response["image_base64"] = image_base64

    return response


# ── SQL Intelligence Editor ───────────────────────────────────────────────────

@router.post("/sql-execute")
async def sql_execute(req: SQLExecuteRequest):
    """
    SQL Intelligence Editor — execute arbitrary SQL via MCP and return results.
    Use for testing queries before attaching them to a widget.
    """
    if not req.sql_query.strip():
        raise HTTPException(status_code=400, detail="SQL query cannot be empty.")

    # Security: only allow SELECT statements
    normalized = req.sql_query.strip().lstrip("(").upper()
    if not normalized.startswith("SELECT") and not normalized.startswith("WITH"):
        raise HTTPException(
            status_code=400,
            detail="Only SELECT / WITH queries are allowed in the SQL editor.",
        )

    result = await execute_widget_query(req.sql_query, req.db_connection_id)

    if "error" in result:
        raise HTTPException(status_code=502, detail=result["error"])

    rows = result.get("rows", [])
    return {
        "row_count": len(rows),
        "rows": rows[:500],
        "query": result.get("query", req.sql_query),
        "raw": result.get("raw"),
    }
