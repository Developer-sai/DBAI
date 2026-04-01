"""MongoDB-based persistent conversation memory manager."""
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from pydantic import BaseModel

logger = logging.getLogger("dbai.mongodb")

try:
    from motor.motor_asyncio import AsyncIOMotorClient
    import pymongo
    MOTOR_AVAILABLE = True
except ImportError:
    MOTOR_AVAILABLE = False
    logger.warning("motor/pymongo not installed – MongoDB persistence disabled.")


class ChatMetadata(BaseModel):
    thread_id: str
    user_id: str
    chat_name: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    message_count: int = 0
    last_message_preview: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    agent_type: str = "react"


class MongoDBMemoryManager:
    def __init__(self, mongodb_url: str, database_name: str, collection_name: str):
        self.mongodb_url = mongodb_url
        self.database_name = database_name
        self.collection_name = collection_name
        self.client = None
        self.db = None
        self.collection = None
        self._text_index_ok = False

    async def connect(self):
        if not MOTOR_AVAILABLE:
            return
        try:
            self.client = AsyncIOMotorClient(self.mongodb_url, serverSelectionTimeoutMS=5000)
            await self.client.admin.command("ping")
            self.db = self.client[self.database_name]
            self.collection = self.db[self.collection_name]
            await self._create_indexes()
            logger.info("MongoDB connected.")
        except Exception as e:
            logger.warning(f"MongoDB connection failed: {e}")
            self.client = None

    async def disconnect(self):
        if self.client:
            self.client.close()

    async def _create_indexes(self):
        if not self.collection:
            return
        try:
            await self.collection.create_index(
                [("thread_id", 1), ("user_id", 1)], unique=True
            )
            await self.collection.create_index([("user_id", 1)])
            await self.collection.create_index([
                ("chat_name", "text"),
                ("messages.content", "text"),
                ("last_message_preview", "text"),
            ])
            self._text_index_ok = True
        except Exception as e:
            logger.warning(f"Index creation warning: {e}")

    # ── CRUD ────────────────────────────────────────────────────────────────

    async def store_conversation(
        self,
        thread_id: str,
        user_id: str,
        messages: List[Dict],
        chat_name: str = "New Chat",
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
        agent_type: str = "react",
    ) -> bool:
        if not self.collection:
            return False
        try:
            existing = await self.collection.find_one({"thread_id": thread_id, "user_id": user_id})
            preserved_name = (existing or {}).get("chat_name") or chat_name
            now = datetime.utcnow()
            preview = self._get_last_message_preview(messages)
            await self.collection.update_one(
                {"thread_id": thread_id, "user_id": user_id},
                {"$set": {
                    "messages": messages,
                    "chat_name": preserved_name,
                    "updated_at": now,
                    "message_count": len(messages),
                    "last_message_preview": preview,
                    "project_id": project_id,
                    "project_name": project_name,
                    "agent_type": agent_type,
                },
                 "$setOnInsert": {"created_at": now}},
                upsert=True,
            )
            return True
        except Exception as e:
            logger.error(f"store_conversation error: {e}")
            return False

    async def get_conversation(self, thread_id: str, user_id: str) -> Optional[Dict]:
        if not self.collection:
            return None
        try:
            doc = await self.collection.find_one({"thread_id": thread_id, "user_id": user_id})
            if doc:
                doc.pop("_id", None)
            return doc
        except Exception as e:
            logger.error(f"get_conversation error: {e}")
            return None

    async def list_user_conversations(
        self,
        user_id: str,
        project_id: Optional[str] = None,
        limit: int = 50,
        skip: int = 0,
    ) -> List[ChatMetadata]:
        if not self.collection:
            return []
        try:
            flt: Dict = {"user_id": user_id}
            if project_id:
                flt["project_id"] = project_id
            projection = {
                "thread_id": 1, "user_id": 1, "chat_name": 1,
                "created_at": 1, "updated_at": 1, "message_count": 1,
                "last_message_preview": 1, "project_id": 1, "project_name": 1,
                "agent_type": 1, "_id": 0,
            }
            cursor = self.collection.find(flt, projection).sort("updated_at", -1).skip(skip).limit(limit)
            return [ChatMetadata(**doc) async for doc in cursor]
        except Exception as e:
            logger.error(f"list_user_conversations error: {e}")
            return []

    async def rename_conversation(self, thread_id: str, user_id: str, new_chat_name: str) -> bool:
        if not self.collection:
            return False
        try:
            res = await self.collection.update_one(
                {"thread_id": thread_id, "user_id": user_id},
                {"$set": {"chat_name": new_chat_name, "updated_at": datetime.utcnow()}},
            )
            return res.modified_count > 0
        except Exception as e:
            logger.error(f"rename_conversation error: {e}")
            return False

    async def delete_conversation(self, thread_id: str, user_id: str) -> bool:
        if not self.collection:
            return False
        try:
            res = await self.collection.delete_one({"thread_id": thread_id, "user_id": user_id})
            return res.deleted_count > 0
        except Exception as e:
            logger.error(f"delete_conversation error: {e}")
            return False

    async def search_conversations(self, user_id: str, query: str, limit: int = 20) -> List[ChatMetadata]:
        if not self.collection:
            return []
        try:
            if self._text_index_ok:
                cursor = self.collection.find(
                    {"$text": {"$search": query}, "user_id": user_id},
                    {"score": {"$meta": "textScore"}, "_id": 0},
                ).sort([("score", {"$meta": "textScore"})]).limit(limit)
            else:
                import re
                pattern = re.compile(query, re.IGNORECASE)
                cursor = self.collection.find(
                    {"user_id": user_id, "$or": [
                        {"chat_name": pattern},
                        {"last_message_preview": pattern},
                    ]},
                    {"_id": 0},
                ).limit(limit)
            results = []
            async for doc in cursor:
                doc.pop("score", None)
                results.append(ChatMetadata(**{k: v for k, v in doc.items() if k in ChatMetadata.model_fields}))
            return results
        except Exception as e:
            logger.error(f"search_conversations error: {e}")
            return []

    async def cleanup_old_conversations(self, days_old: int = 30) -> int:
        if not self.collection:
            return 0
        cutoff = datetime.utcnow() - timedelta(days=days_old)
        res = await self.collection.delete_many({"updated_at": {"$lt": cutoff}})
        return res.deleted_count

    # ── Helpers ─────────────────────────────────────────────────────────────

    def _truncate_text(self, text: str, max_length: int) -> str:
        text = text.strip()
        return text if len(text) <= max_length else text[:max_length] + "..."

    def _get_last_message_preview(self, messages: List[Dict]) -> Optional[str]:
        for msg in reversed(messages):
            if msg.get("role") == "system":
                continue
            content = msg.get("content", "")
            if content:
                return self._truncate_text(str(content), 100)
        return None
