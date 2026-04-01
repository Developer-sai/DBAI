"""Pydantic models for the Alerts & Scheduling feature."""
import uuid
from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field


# ── Alert models ──────────────────────────────────────────────────────────────

class Alert(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    description: Optional[str] = None
    kpi_query: str              # SQL query to evaluate
    db_connection_id: str       # MCP server to run it on
    threshold: float
    operator: str               # gt, lt, gte, lte, eq, ne
    frequency_minutes: int = 60 # How often to check
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_checked_at: Optional[datetime] = None
    last_value: Optional[float] = None
    consecutive_triggers: int = 0


class AlertEvent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    alert_id: str
    user_id: str
    alert_name: str
    triggered_at: datetime = Field(default_factory=datetime.utcnow)
    current_value: float
    threshold: float
    operator: str
    message: str
    is_read: bool = False


# ── Schedule models ───────────────────────────────────────────────────────────

class Schedule(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    description: Optional[str] = None
    cron_expr: str              # Standard cron: "0 9 * * 1" = Mon 9am
    dashboard_id: Optional[str] = None
    query: Optional[str] = None
    db_connection_id: Optional[str] = None
    report_config: Optional[Any] = None  # Extra config for report generation
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    next_run: Optional[datetime] = None
    last_run: Optional[datetime] = None


# ── Request models ────────────────────────────────────────────────────────────

VALID_OPERATORS = {"gt", "lt", "gte", "lte", "eq", "ne"}


class CreateAlertRequest(BaseModel):
    name: str
    description: Optional[str] = None
    kpi_query: str
    db_connection_id: str
    threshold: float
    operator: str
    frequency_minutes: int = 60


class UpdateAlertRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    kpi_query: Optional[str] = None
    db_connection_id: Optional[str] = None
    threshold: Optional[float] = None
    operator: Optional[str] = None
    frequency_minutes: Optional[int] = None
    is_active: Optional[bool] = None


class CreateScheduleRequest(BaseModel):
    name: str
    description: Optional[str] = None
    cron_expr: str
    dashboard_id: Optional[str] = None
    query: Optional[str] = None
    db_connection_id: Optional[str] = None
    report_config: Optional[Any] = None


class UpdateScheduleRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    cron_expr: Optional[str] = None
    dashboard_id: Optional[str] = None
    query: Optional[str] = None
    db_connection_id: Optional[str] = None
    is_active: Optional[bool] = None


# ── Response models ───────────────────────────────────────────────────────────

class AlertsListResponse(BaseModel):
    alerts: List[Alert]
    total_count: int


class SchedulesListResponse(BaseModel):
    schedules: List[Schedule]
    total_count: int


class AlertEventsResponse(BaseModel):
    events: List[AlertEvent]
    total_count: int
