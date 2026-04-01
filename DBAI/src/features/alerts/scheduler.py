"""APScheduler setup for periodic alert evaluation and scheduled reports."""
import logging
from typing import Optional

logger = logging.getLogger("dbai.alerts.scheduler")

_scheduler = None
_alerts_manager = None


def init_scheduler(alerts_manager):
    """Initialize APScheduler with the given alerts MongoDB manager."""
    global _scheduler, _alerts_manager
    _alerts_manager = alerts_manager
    try:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        _scheduler = AsyncIOScheduler(timezone="UTC")
        logger.info("APScheduler initialized.")
        return _scheduler
    except ImportError:
        logger.warning("APScheduler not installed – scheduled alerts disabled. Run: pip install APScheduler")
        return None


def start_scheduler():
    """Start the scheduler and register the default alert evaluation job."""
    if _scheduler is None:
        return

    # Register alert evaluation job — runs every 5 minutes
    _scheduler.add_job(
        _run_alert_checks,
        trigger="interval",
        minutes=5,
        id="alert_evaluation",
        replace_existing=True,
        max_instances=1,
    )

    _scheduler.start()
    logger.info("Scheduler started. Alert evaluation every 5 minutes.")


def stop_scheduler():
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")


async def _run_alert_checks():
    """Async job: run all active alert evaluations."""
    if _alerts_manager is None:
        return
    try:
        from .service import run_all_alert_checks
        await run_all_alert_checks(_alerts_manager)
    except Exception as e:
        logger.error(f"Alert evaluation job error: {e}")


def add_cron_job(schedule_id: str, cron_expr: str, callback):
    """Add a cron-based job for a user-defined schedule."""
    if _scheduler is None:
        logger.warning("Scheduler not available; cannot add cron job.")
        return

    # Parse cron expression: "minute hour day month day_of_week"
    parts = cron_expr.strip().split()
    if len(parts) != 5:
        logger.warning(f"Invalid cron expression '{cron_expr}' for schedule {schedule_id}")
        return

    minute, hour, day, month, day_of_week = parts
    try:
        _scheduler.add_job(
            callback,
            trigger="cron",
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
            id=f"schedule_{schedule_id}",
            replace_existing=True,
            max_instances=1,
        )
        logger.info(f"Cron job added: schedule_id={schedule_id}, cron={cron_expr}")
    except Exception as e:
        logger.error(f"Failed to add cron job {schedule_id}: {e}")


def remove_cron_job(schedule_id: str):
    if _scheduler is None:
        return
    job_id = f"schedule_{schedule_id}"
    try:
        _scheduler.remove_job(job_id)
        logger.info(f"Cron job removed: {job_id}")
    except Exception:
        pass  # Job may not exist
