"""Hybrid memory manager combining Redis (STM) and MongoDB (LTM)."""
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from .mongodb_memory import ChatMetadata, MongoDBMemoryManager

logger = logging.getLogger("dbai.hybrid_memory")

try:
    import redis.asyncio as aioredis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    logger.warning("redis-py not installed – Redis caching disabled.")


class _DatetimeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


class HybridMemoryManager:
    def __init__(
        self,
        redis_url: str,
        mongodb_url: str,
        mongodb_database: str,
        mongodb_collection: str,
        redis_ttl: int = 3600,
    ):
        self.redis_url = redis_url
        self.redis_ttl = redis_ttl
        self.redis_client = None
        self.mongodb_manager = MongoDBMemoryManager(mongodb_url, mongodb_database, mongodb_collection)

    async def connect(self):
        if REDIS_AVAILABLE:
            try:
                self.redis_client = aioredis.from_url(self.redis_url, decode_responses=True)
                await self.redis_client.ping()
                logger.info("Redis connected.")
            except Exception as e:
                logger.warning(f"Redis connection failed: {e}")
                self.redis_client = None
        await self.mongodb_manager.connect()

    async def disconnect(self):
        if self.redis_client:
            await self.redis_client.aclose()
        await self.mongodb_manager.disconnect()

    def _key(self, thread_id: str, user_id: str) -> str:
        return f"chat:{user_id}:{thread_id}"

    # ── Core ops ────────────────────────────────────────────────────────────

    async def get_conversation(self, thread_id: str, user_id: str) -> Optional[Dict]:
        # 1. Try Redis
        if self.redis_client:
            try:
                raw = await self.redis_client.get(self._key(thread_id, user_id))
                if raw:
                    return json.loads(raw)
            except Exception as e:
                logger.warning(f"Redis get error: {e}")

        # 2. Fallback to MongoDB
        doc = await self.mongodb_manager.get_conversation(thread_id, user_id)
        if doc:
            await self._cache_in_redis(thread_id, user_id, doc)
        return doc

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
        payload = {
            "messages": messages,
            "chat_name": chat_name,
            "project_id": project_id,
            "project_name": project_name,
            "agent_type": agent_type,
        }
        await self._store_in_redis(thread_id, user_id, **payload)
        return await self.mongodb_manager.store_conversation(
            thread_id, user_id, messages, chat_name, project_id, project_name, agent_type
        )

    async def rename_conversation(self, thread_id: str, user_id: str, new_chat_name: str) -> bool:
        # Update Redis cache if present
        if self.redis_client:
            try:
                raw = await self.redis_client.get(self._key(thread_id, user_id))
                if raw:
                    data = json.loads(raw)
                    data["chat_name"] = new_chat_name
                    await self.redis_client.setex(
                        self._key(thread_id, user_id), self.redis_ttl,
                        json.dumps(data, cls=_DatetimeEncoder)
                    )
            except Exception as e:
                logger.warning(f"Redis rename error: {e}")
        return await self.mongodb_manager.rename_conversation(thread_id, user_id, new_chat_name)

    async def delete_conversation(self, thread_id: str, user_id: str) -> bool:
        if self.redis_client:
            try:
                await self.redis_client.delete(self._key(thread_id, user_id))
            except Exception as e:
                logger.warning(f"Redis delete error: {e}")
        return await self.mongodb_manager.delete_conversation(thread_id, user_id)

    async def list_user_conversations(
        self, user_id: str, project_id: Optional[str] = None, limit: int = 50, skip: int = 0
    ) -> List[ChatMetadata]:
        return await self.mongodb_manager.list_user_conversations(user_id, project_id, limit, skip)

    async def search_conversations(self, user_id: str, query: str, limit: int = 20) -> List[ChatMetadata]:
        return await self.mongodb_manager.search_conversations(user_id, query, limit)

    async def get_memory_stats(self) -> Dict[str, Any]:
        stats: Dict[str, Any] = {
            "redis": {"connected": False, "total_keys": 0, "chat_keys": 0},
            "mongodb": {"connected": False, "total_conversations": 0},
        }
        if self.redis_client:
            try:
                await self.redis_client.ping()
                stats["redis"]["connected"] = True
                stats["redis"]["total_keys"] = await self.redis_client.dbsize()
                keys = await self.redis_client.keys("chat:*")
                stats["redis"]["chat_keys"] = len(keys)
            except Exception:
                pass
        if self.mongodb_manager.collection is not None:
            try:
                stats["mongodb"]["connected"] = True
                stats["mongodb"]["total_conversations"] = await self.mongodb_manager.collection.count_documents({})
            except Exception:
                pass
        return stats

    async def health_check(self) -> Dict[str, bool]:
        redis_ok = False
        mongo_ok = False
        if self.redis_client:
            try:
                await self.redis_client.ping()
                redis_ok = True
            except Exception:
                pass
        if self.mongodb_manager.client is not None:
            try:
                await self.mongodb_manager.client.admin.command("ping")
                mongo_ok = True
            except Exception:
                pass
        return {"redis": redis_ok, "mongodb": mongo_ok, "overall": redis_ok and mongo_ok}

    # ── Internal helpers ────────────────────────────────────────────────────

    async def _store_in_redis(self, thread_id: str, user_id: str, **payload):
        if not self.redis_client:
            return
        try:
            await self.redis_client.setex(
                self._key(thread_id, user_id),
                self.redis_ttl,
                json.dumps(payload, cls=_DatetimeEncoder),
            )
        except Exception as e:
            logger.warning(f"Redis store error: {e}")

    async def _cache_in_redis(self, thread_id: str, user_id: str, mongo_data: Dict):
        if not self.redis_client:
            return
        try:
            await self.redis_client.setex(
                self._key(thread_id, user_id),
                self.redis_ttl,
                json.dumps(mongo_data, cls=_DatetimeEncoder),
            )
        except Exception as e:
            logger.warning(f"Redis cache error: {e}")

    async def clear_redis_cache(self, user_id: Optional[str] = None) -> int:
        if not self.redis_client:
            return 0
        pattern = f"chat:{user_id}:*" if user_id else "chat:*"
        keys = await self.redis_client.keys(pattern)
        if keys:
            await self.redis_client.delete(*keys)
        return len(keys)
