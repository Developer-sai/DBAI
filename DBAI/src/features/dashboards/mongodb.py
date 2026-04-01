"""MongoDB persistence for AI Dashboards."""
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger("dbai.dashboards.mongodb")

try:
    from motor.motor_asyncio import AsyncIOMotorClient
    import pymongo
    MOTOR_AVAILABLE = True
except ImportError:
    MOTOR_AVAILABLE = False
    logger.warning("motor/pymongo not installed – Dashboard persistence disabled.")


class DashboardsMongoManager:
    def __init__(self, mongodb_url: str, database_name: str, collection_name: str = "dashboards"):
        self.mongodb_url = mongodb_url
        self.database_name = database_name
        self.collection_name = collection_name
        self.client = None
        self.db = None
        self.collection = None

    async def connect(self):
        if not MOTOR_AVAILABLE:
            return
        try:
            self.client = AsyncIOMotorClient(self.mongodb_url, serverSelectionTimeoutMS=5000)
            await self.client.admin.command("ping")
            self.db = self.client[self.database_name]
            self.collection = self.db[self.collection_name]
            await self._create_indexes()
            logger.info("Dashboards MongoDB connected.")
        except Exception as e:
            logger.warning(f"Dashboard MongoDB connection failed: {e}")
            self.client = None

    async def disconnect(self):
        if self.client:
            self.client.close()

    async def _create_indexes(self):
        if not self.collection:
            return
        try:
            await self.collection.create_index([("id", 1)], unique=True)
            await self.collection.create_index([("user_id", 1)])
            await self.collection.create_index([("user_id", 1), ("updated_at", -1)])
        except Exception as e:
            logger.warning(f"Dashboard index creation warning: {e}")

    # ── CRUD ─────────────────────────────────────────────────────────────────

    async def create_dashboard(self, dashboard_doc: Dict[str, Any]) -> bool:
        if not self.collection:
            return False
        try:
            await self.collection.insert_one(dashboard_doc)
            return True
        except Exception as e:
            logger.error(f"create_dashboard error: {e}")
            return False

    async def get_dashboard(self, dashboard_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        if not self.collection:
            return None
        try:
            doc = await self.collection.find_one({"id": dashboard_id, "user_id": user_id})
            if doc:
                doc.pop("_id", None)
            return doc
        except Exception as e:
            logger.error(f"get_dashboard error: {e}")
            return None

    async def list_dashboards(self, user_id: str) -> List[Dict[str, Any]]:
        if not self.collection:
            return []
        try:
            cursor = self.collection.find(
                {"user_id": user_id},
                {"_id": 0, "id": 1, "name": 1, "description": 1, "widgets": 1,
                 "created_at": 1, "updated_at": 1},
            ).sort("updated_at", -1)
            return await cursor.to_list(length=100)
        except Exception as e:
            logger.error(f"list_dashboards error: {e}")
            return []

    async def update_dashboard(
        self, dashboard_id: str, user_id: str, updates: Dict[str, Any]
    ) -> bool:
        if not self.collection:
            return False
        try:
            updates["updated_at"] = datetime.utcnow()
            result = await self.collection.update_one(
                {"id": dashboard_id, "user_id": user_id},
                {"$set": updates},
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"update_dashboard error: {e}")
            return False

    async def delete_dashboard(self, dashboard_id: str, user_id: str) -> bool:
        if not self.collection:
            return False
        try:
            result = await self.collection.delete_one({"id": dashboard_id, "user_id": user_id})
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"delete_dashboard error: {e}")
            return False

    # ── Widget ops (operate on the embedded widgets array) ───────────────────

    async def add_widget(self, dashboard_id: str, user_id: str, widget_doc: Dict[str, Any]) -> bool:
        if not self.collection:
            return False
        try:
            result = await self.collection.update_one(
                {"id": dashboard_id, "user_id": user_id},
                {
                    "$push": {"widgets": widget_doc},
                    "$set": {"updated_at": datetime.utcnow()},
                },
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"add_widget error: {e}")
            return False

    async def update_widget(
        self, dashboard_id: str, user_id: str, widget_id: str, widget_updates: Dict[str, Any]
    ) -> bool:
        if not self.collection:
            return False
        try:
            set_fields = {f"widgets.$.{k}": v for k, v in widget_updates.items()}
            set_fields["updated_at"] = datetime.utcnow()
            result = await self.collection.update_one(
                {"id": dashboard_id, "user_id": user_id, "widgets.id": widget_id},
                {"$set": set_fields},
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"update_widget error: {e}")
            return False

    async def remove_widget(self, dashboard_id: str, user_id: str, widget_id: str) -> bool:
        if not self.collection:
            return False
        try:
            result = await self.collection.update_one(
                {"id": dashboard_id, "user_id": user_id},
                {
                    "$pull": {"widgets": {"id": widget_id}},
                    "$set": {"updated_at": datetime.utcnow()},
                },
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"remove_widget error: {e}")
            return False

    async def get_widget(
        self, dashboard_id: str, user_id: str, widget_id: str
    ) -> Optional[Dict[str, Any]]:
        if not self.collection:
            return None
        try:
            doc = await self.collection.find_one(
                {"id": dashboard_id, "user_id": user_id},
                {"widgets": {"$elemMatch": {"id": widget_id}}},
            )
            if doc and doc.get("widgets"):
                return doc["widgets"][0]
            return None
        except Exception as e:
            logger.error(f"get_widget error: {e}")
            return None
