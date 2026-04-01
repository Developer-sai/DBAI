"""Alerts & Scheduling REST API endpoints + SSE stream."""
import asyncio
import json
import logging
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from .models import (
    Alert, AlertEvent, AlertEventsResponse, AlertsListResponse,
    CreateAlertRequest, CreateScheduleRequest, Schedule,
    SchedulesListResponse, UpdateAlertRequest, UpdateScheduleRequest,
    VALID_OPERATORS,
)
from .mongodb import AlertsMongoManager
from .scheduler import add_cron_job, remove_cron_job
from .service import evaluate_alert, subscribe_user, unsubscribe_user

logger = logging.getLogger("dbai.alerts")

router = APIRouter(tags=["alerts"])

_alerts_manager: Optional[AlertsMongoManager] = None


def init_alerts_manager(mongodb_url: str, mongodb_db: str) -> AlertsMongoManager:
    global _alerts_manager
    _alerts_manager = AlertsMongoManager(mongodb_url, mongodb_db)
    return _alerts_manager


def get_manager() -> AlertsMongoManager:
    if _alerts_manager is None:
        raise HTTPException(status_code=503, detail="Alerts manager not initialized.")
    return _alerts_manager


# ── SSE stream ────────────────────────────────────────────────────────────────

@router.get("/alerts/stream")
async def alert_stream(user_id: str = Query(...)):
    """
    Server-Sent Events stream for real-time in-app alert notifications.

    Connect once and receive alert events as they fire.
    Heartbeat every 30 seconds to keep connection alive.
    """
    q = subscribe_user(user_id)

    async def event_generator():
        try:
            yield f"data: {json.dumps({'type': 'connected', 'user_id': user_id})}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=30.0)
                    # Serialize datetimes
                    if isinstance(event.get("triggered_at"), datetime):
                        event = {**event, "triggered_at": event["triggered_at"].isoformat()}
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    # Heartbeat
                    yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            unsubscribe_user(user_id, q)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ── Alerts CRUD ───────────────────────────────────────────────────────────────

@router.post("/alerts", response_model=Alert, status_code=201)
async def create_alert(req: CreateAlertRequest, user_id: str = Query(...)):
    if req.operator not in VALID_OPERATORS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid operator '{req.operator}'. Choose from: {', '.join(sorted(VALID_OPERATORS))}",
        )
    if req.frequency_minutes < 1:
        raise HTTPException(status_code=400, detail="frequency_minutes must be >= 1")

    mgr = get_manager()
    alert = Alert(
        user_id=user_id,
        name=req.name,
        description=req.description,
        kpi_query=req.kpi_query,
        db_connection_id=req.db_connection_id,
        threshold=req.threshold,
        operator=req.operator,
        frequency_minutes=req.frequency_minutes,
    )
    doc = alert.model_dump()
    ok = await mgr.create_alert(doc)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to create alert.")
    return alert


@router.get("/alerts", response_model=AlertsListResponse)
async def list_alerts(user_id: str = Query(...)):
    mgr = get_manager()
    docs = await mgr.list_alerts(user_id)
    alerts = [Alert(**d) for d in docs]
    return AlertsListResponse(alerts=alerts, total_count=len(alerts))


@router.get("/alerts/{alert_id}", response_model=Alert)
async def get_alert(alert_id: str, user_id: str = Query(...)):
    mgr = get_manager()
    doc = await mgr.get_alert(alert_id, user_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Alert not found.")
    return Alert(**doc)


@router.put("/alerts/{alert_id}", response_model=Alert)
async def update_alert(alert_id: str, req: UpdateAlertRequest, user_id: str = Query(...)):
    mgr = get_manager()
    updates = req.model_dump(exclude_none=True)
    if "operator" in updates and updates["operator"] not in VALID_OPERATORS:
        raise HTTPException(status_code=400, detail=f"Invalid operator. Choose from: {', '.join(sorted(VALID_OPERATORS))}")
    ok = await mgr.update_alert(alert_id, user_id, updates)
    if not ok:
        raise HTTPException(status_code=404, detail="Alert not found.")
    doc = await mgr.get_alert(alert_id, user_id)
    return Alert(**doc)


@router.delete("/alerts/{alert_id}")
async def delete_alert(alert_id: str, user_id: str = Query(...)):
    mgr = get_manager()
    ok = await mgr.delete_alert(alert_id, user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Alert not found.")
    return {"success": True}


@router.get("/alerts/{alert_id}/history", response_model=AlertEventsResponse)
async def get_alert_history(
    alert_id: str,
    user_id: str = Query(...),
    limit: int = Query(50, ge=1, le=200),
):
    mgr = get_manager()
    # Verify ownership
    doc = await mgr.get_alert(alert_id, user_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Alert not found.")
    events_docs = await mgr.get_alert_events(alert_id, limit)
    events = [AlertEvent(**e) for e in events_docs]
    return AlertEventsResponse(events=events, total_count=len(events))


@router.post("/alerts/{alert_id}/evaluate")
async def trigger_alert_evaluation(alert_id: str, user_id: str = Query(...)):
    """Manually trigger evaluation of a specific alert."""
    mgr = get_manager()
    doc = await mgr.get_alert(alert_id, user_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Alert not found.")
    fired = await evaluate_alert(doc, mgr)
    return {"triggered": fired is not None, "event": fired}


@router.get("/alerts/unread/events")
async def get_unread_events(user_id: str = Query(...)):
    """Get all unread alert events for a user."""
    mgr = get_manager()
    events = await mgr.get_unread_events(user_id)
    return {"events": events, "count": len(events)}


@router.post("/alerts/events/mark-read")
async def mark_events_read(event_ids: List[str], user_id: str = Query(...)):
    """Mark alert events as read."""
    mgr = get_manager()
    count = await mgr.mark_events_read(event_ids, user_id)
    return {"marked_read": count}


# ── Schedules CRUD ────────────────────────────────────────────────────────────

@router.post("/schedules", response_model=Schedule, status_code=201)
async def create_schedule(req: CreateScheduleRequest, user_id: str = Query(...)):
    # Validate cron expression
    parts = req.cron_expr.strip().split()
    if len(parts) != 5:
        raise HTTPException(
            status_code=400,
            detail="cron_expr must have 5 fields: minute hour day month day_of_week",
        )

    mgr = get_manager()
    schedule = Schedule(
        user_id=user_id,
        name=req.name,
        description=req.description,
        cron_expr=req.cron_expr,
        dashboard_id=req.dashboard_id,
        query=req.query,
        db_connection_id=req.db_connection_id,
        report_config=req.report_config,
    )
    doc = schedule.model_dump()
    ok = await mgr.create_schedule(doc)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to create schedule.")

    # Register the cron job in the scheduler
    async def _schedule_job():
        logger.info(f"Scheduled job running: {schedule.name} (id={schedule.id})")
        # Update last_run
        await mgr.update_schedule(schedule.id, user_id, {"last_run": datetime.utcnow()})

    add_cron_job(schedule.id, req.cron_expr, _schedule_job)
    return schedule


@router.get("/schedules", response_model=SchedulesListResponse)
async def list_schedules(user_id: str = Query(...)):
    mgr = get_manager()
    docs = await mgr.list_schedules(user_id)
    schedules = [Schedule(**d) for d in docs]
    return SchedulesListResponse(schedules=schedules, total_count=len(schedules))


@router.get("/schedules/{schedule_id}", response_model=Schedule)
async def get_schedule(schedule_id: str, user_id: str = Query(...)):
    mgr = get_manager()
    doc = await mgr.get_schedule(schedule_id, user_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    return Schedule(**doc)


@router.put("/schedules/{schedule_id}", response_model=Schedule)
async def update_schedule(
    schedule_id: str, req: UpdateScheduleRequest, user_id: str = Query(...)
):
    mgr = get_manager()
    updates = req.model_dump(exclude_none=True)

    if "cron_expr" in updates:
        parts = updates["cron_expr"].strip().split()
        if len(parts) != 5:
            raise HTTPException(status_code=400, detail="Invalid cron_expr: must have 5 fields.")

    ok = await mgr.update_schedule(schedule_id, user_id, updates)
    if not ok:
        raise HTTPException(status_code=404, detail="Schedule not found.")

    # Re-register cron job if cron_expr changed
    if "cron_expr" in updates:
        doc = await mgr.get_schedule(schedule_id, user_id)

        async def _updated_job():
            logger.info(f"Updated schedule job running: {doc['name']} (id={schedule_id})")
            await mgr.update_schedule(schedule_id, user_id, {"last_run": datetime.utcnow()})

        add_cron_job(schedule_id, updates["cron_expr"], _updated_job)

    doc = await mgr.get_schedule(schedule_id, user_id)
    return Schedule(**doc)


@router.delete("/schedules/{schedule_id}")
async def delete_schedule(schedule_id: str, user_id: str = Query(...)):
    mgr = get_manager()
    ok = await mgr.delete_schedule(schedule_id, user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    remove_cron_job(schedule_id)
    return {"success": True}
