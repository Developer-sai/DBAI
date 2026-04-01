"""MongoDB persistence for Alerts & Scheduling."""
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger("dbai.alerts.mongodb")

try:
    from motor.motor_asyncio import AsyncIOMotorClient
    MOTOR_AVAILABLE = True
except ImportError:
    MOTOR_AVAILABLE = False
    logger.warning("motor not installed – Alerts persistence disabled.")


class AlertsMongoManager:
    def __init__(self, mongodb_url: str, database_name: str):
        self.mongodb_url = mongodb_url
        self.database_name = database_name
        self.client = None
        self.db = None
        self.alerts_col = None
        self.events_col = None
        self.schedules_col = None

    async def connect(self):
        if not MOTOR_AVAILABLE:
            return
        try:
            self.client = AsyncIOMotorClient(self.mongodb_url, serverSelectionTimeoutMS=5000)
            await self.client.admin.command("ping")
            self.db = self.client[self.database_name]
            self.alerts_col = self.db["alerts"]
            self.events_col = self.db["alert_events"]
            self.schedules_col = self.db["schedules"]
            await self._create_indexes()
            logger.info("Alerts MongoDB connected.")
        except Exception as e:
            logger.warning(f"Alerts MongoDB connection failed: {e}")
            self.client = None

    async def disconnect(self):
        if self.client:
            self.client.close()

    async def _create_indexes(self):
        try:
            await self.alerts_col.create_index([("id", 1)], unique=True)
            await self.alerts_col.create_index([("user_id", 1)])
            await self.alerts_col.create_index([("is_active", 1)])
            await self.events_col.create_index([("alert_id", 1)])
            await self.events_col.create_index([("user_id", 1), ("triggered_at", -1)])
            await self.events_col.create_index([("is_read", 1), ("user_id", 1)])
            await self.schedules_col.create_index([("id", 1)], unique=True)
            await self.schedules_col.create_index([("user_id", 1)])
            await self.schedules_col.create_index([("is_active", 1)])
        except Exception as e:
            logger.warning(f"Alerts index creation: {e}")

    # ── Alerts CRUD ───────────────────────────────────────────────────────────

    async def create_alert(self, alert_doc: Dict[str, Any]) -> bool:
        if not self.alerts_col:
            return False
        try:
            await self.alerts_col.insert_one(alert_doc)
            return True
        except Exception as e:
            logger.error(f"create_alert error: {e}")
            return False

    async def get_alert(self, alert_id: str, user_id: str) -> Optional[Dict]:
        if not self.alerts_col:
            return None
        try:
            doc = await self.alerts_col.find_one({"id": alert_id, "user_id": user_id})
            if doc:
                doc.pop("_id", None)
            return doc
        except Exception as e:
            logger.error(f"get_alert error: {e}")
            return None

    async def list_alerts(self, user_id: str) -> List[Dict]:
        if not self.alerts_col:
            return []
        try:
            cursor = self.alerts_col.find({"user_id": user_id}, {"_id": 0}).sort("created_at", -1)
            return await cursor.to_list(length=200)
        except Exception as e:
            logger.error(f"list_alerts error: {e}")
            return []

    async def list_active_alerts(self) -> List[Dict]:
        """Return all active alerts across all users (for the scheduler)."""
        if not self.alerts_col:
            return []
        try:
            cursor = self.alerts_col.find({"is_active": True}, {"_id": 0})
            return await cursor.to_list(length=1000)
        except Exception as e:
            logger.error(f"list_active_alerts error: {e}")
            return []

    async def update_alert(self, alert_id: str, user_id: str, updates: Dict) -> bool:
        if not self.alerts_col:
            return False
        try:
            updates["updated_at"] = datetime.utcnow()
            result = await self.alerts_col.update_one(
                {"id": alert_id, "user_id": user_id}, {"$set": updates}
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"update_alert error: {e}")
            return False

    async def delete_alert(self, alert_id: str, user_id: str) -> bool:
        if not self.alerts_col:
            return False
        try:
            result = await self.alerts_col.delete_one({"id": alert_id, "user_id": user_id})
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"delete_alert error: {e}")
            return False

    # ── Alert Events ──────────────────────────────────────────────────────────

    async def create_event(self, event_doc: Dict) -> bool:
        if not self.events_col:
            return False
        try:
            await self.events_col.insert_one(event_doc)
            return True
        except Exception as e:
            logger.error(f"create_event error: {e}")
            return False

    async def get_alert_events(self, alert_id: str, limit: int = 50) -> List[Dict]:
        if not self.events_col:
            return []
        try:
            cursor = self.events_col.find(
                {"alert_id": alert_id}, {"_id": 0}
            ).sort("triggered_at", -1).limit(limit)
            return await cursor.to_list(length=limit)
        except Exception as e:
            logger.error(f"get_alert_events error: {e}")
            return []

    async def get_unread_events(self, user_id: str) -> List[Dict]:
        if not self.events_col:
            return []
        try:
            cursor = self.events_col.find(
                {"user_id": user_id, "is_read": False}, {"_id": 0}
            ).sort("triggered_at", -1).limit(100)
            return await cursor.to_list(length=100)
        except Exception as e:
            logger.error(f"get_unread_events error: {e}")
            return []

    async def mark_events_read(self, event_ids: List[str], user_id: str) -> int:
        if not self.events_col:
            return 0
        try:
            result = await self.events_col.update_many(
                {"id": {"$in": event_ids}, "user_id": user_id},
                {"$set": {"is_read": True}},
            )
            return result.modified_count
        except Exception as e:
            logger.error(f"mark_events_read error: {e}")
            return 0

    # ── Schedules CRUD ────────────────────────────────────────────────────────

    async def create_schedule(self, schedule_doc: Dict) -> bool:
        if not self.schedules_col:
            return False
        try:
            await self.schedules_col.insert_one(schedule_doc)
            return True
        except Exception as e:
            logger.error(f"create_schedule error: {e}")
            return False

    async def get_schedule(self, schedule_id: str, user_id: str) -> Optional[Dict]:
        if not self.schedules_col:
            return None
        try:
            doc = await self.schedules_col.find_one({"id": schedule_id, "user_id": user_id})
            if doc:
                doc.pop("_id", None)
            return doc
        except Exception as e:
            logger.error(f"get_schedule error: {e}")
            return None

    async def list_schedules(self, user_id: str) -> List[Dict]:
        if not self.schedules_col:
            return []
        try:
            cursor = self.schedules_col.find({"user_id": user_id}, {"_id": 0}).sort("created_at", -1)
            return await cursor.to_list(length=200)
        except Exception as e:
            logger.error(f"list_schedules error: {e}")
            return []

    async def list_active_schedules(self) -> List[Dict]:
        if not self.schedules_col:
            return []
        try:
            cursor = self.schedules_col.find({"is_active": True}, {"_id": 0})
            return await cursor.to_list(length=1000)
        except Exception as e:
            logger.error(f"list_active_schedules error: {e}")
            return []

    async def update_schedule(self, schedule_id: str, user_id: str, updates: Dict) -> bool:
        if not self.schedules_col:
            return False
        try:
            updates["updated_at"] = datetime.utcnow()
            result = await self.schedules_col.update_one(
                {"id": schedule_id, "user_id": user_id}, {"$set": updates}
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"update_schedule error: {e}")
            return False

    async def delete_schedule(self, schedule_id: str, user_id: str) -> bool:
        if not self.schedules_col:
            return False
        try:
            result = await self.schedules_col.delete_one({"id": schedule_id, "user_id": user_id})
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"delete_schedule error: {e}")
            return False
