"""Pydantic models for the AI Dashboards feature."""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Widget models ─────────────────────────────────────────────────────────────

class WidgetPosition(BaseModel):
    x: int = 0
    y: int = 0
    w: int = 6   # width in grid columns (out of 12)
    h: int = 4   # height in grid rows


class WidgetFilter(BaseModel):
    column: str
    operator: str  # eq, ne, gt, lt, gte, lte, like, in
    value: Any


class Widget(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str  # bar, line, pie, area, donut, scatter, kpi, table
    title: str
    sql_query: Optional[str] = None
    db_connection_id: Optional[str] = None  # MCP server name (e.g. "mysql")
    chart_config: Optional[Dict[str, Any]] = None
    position: WidgetPosition = Field(default_factory=WidgetPosition)
    filters: Optional[List[WidgetFilter]] = None
    last_data: Optional[Dict[str, Any]] = None
    last_refreshed_at: Optional[datetime] = None
    ai_summary: Optional[str] = None


# ── Dashboard models ──────────────────────────────────────────────────────────

class Dashboard(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    description: Optional[str] = None
    widgets: List[Widget] = Field(default_factory=list)
    filters: Optional[Dict[str, Any]] = None  # Global dashboard filters
    is_public: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# ── Request/Response models ───────────────────────────────────────────────────

class CreateDashboardRequest(BaseModel):
    name: str
    description: Optional[str] = None
    filters: Optional[Dict[str, Any]] = None


class UpdateDashboardRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    filters: Optional[Dict[str, Any]] = None
    is_public: Optional[bool] = None


class AddWidgetRequest(BaseModel):
    type: str
    title: str
    sql_query: Optional[str] = None
    db_connection_id: Optional[str] = None
    chart_config: Optional[Dict[str, Any]] = None
    position: Optional[WidgetPosition] = None
    filters: Optional[List[WidgetFilter]] = None


class UpdateWidgetRequest(BaseModel):
    type: Optional[str] = None
    title: Optional[str] = None
    sql_query: Optional[str] = None
    db_connection_id: Optional[str] = None
    chart_config: Optional[Dict[str, Any]] = None
    position: Optional[WidgetPosition] = None
    filters: Optional[List[WidgetFilter]] = None


class RefreshWidgetRequest(BaseModel):
    filters: Optional[List[WidgetFilter]] = None  # Override widget-level filters


class SQLExecuteRequest(BaseModel):
    sql_query: str
    db_connection_id: str
    user_id: str


class DashboardSummary(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    widget_count: int
    created_at: datetime
    updated_at: datetime


class DashboardsListResponse(BaseModel):
    dashboards: List[DashboardSummary]
    total_count: int
