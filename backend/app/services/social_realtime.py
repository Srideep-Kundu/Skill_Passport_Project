from __future__ import annotations

import json
import logging
import time
import uuid
from collections import defaultdict
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings

logger = logging.getLogger(__name__)
INSTANCE_ID = uuid.uuid4().hex


class SocialRealtimeHub:
    """In-process WebSocket connection registry backed by Redis Pub/Sub and presence TTLs."""

    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)
        self._local_presence_until: dict[uuid.UUID, float] = {}

    async def register(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        self._connections[user_id].add(websocket)
        await self.touch_presence(user_id, online=True)

    async def unregister(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        sockets = self._connections.get(user_id)
        if sockets and websocket in sockets:
            sockets.remove(websocket)
        remaining = len(sockets) if sockets else 0
        if sockets is not None and not sockets:
            self._connections.pop(user_id, None)
        if remaining == 0:
            await self.touch_presence(user_id, online=False)

    async def touch_presence(self, user_id: uuid.UUID, online: bool = True) -> None:
        now = time.time()
        if online:
            self._local_presence_until[user_id] = now + 90.0
        else:
            self._local_presence_until.pop(user_id, None)

        settings = get_settings()
        if not settings.redis_url:
            return
        key = f"skill-passport:social:presence:{user_id}"
        try:
            client = Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
            try:
                if online:
                    await client.set(key, "1", ex=90)
                else:
                    await client.delete(key)
            finally:
                await client.aclose()
        except (RedisError, OSError) as exc:
            # Presence degrades cleanly to local process tracking when Redis is absent in tests
            logger.debug("social_presence_redis_unavailable", extra={"error": str(exc)})
            return

    async def batch_online_status(self, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, bool]:
        if not user_ids:
            return {}
        now = time.time()
        result: dict[uuid.UUID, bool] = {
            uid: (uid in self._connections or self._local_presence_until.get(uid, 0.0) > now)
            for uid in user_ids
        }
        settings = get_settings()
        if not settings.redis_url:
            return result
        try:
            client = Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
            try:
                keys = [f"skill-passport:social:presence:{uid}" for uid in user_ids]
                values = await client.mget(keys)
                for uid, val in zip(user_ids, values):
                    if val is not None:
                        result[uid] = True
            finally:
                await client.aclose()
        except (RedisError, OSError) as exc:
            logger.debug("social_presence_batch_redis_unavailable", extra={"error": str(exc)})
            return result
        return result

    async def send_local(self, user_id: uuid.UUID, event: dict[str, Any]) -> None:
        sockets = list(self._connections.get(user_id, set()))
        if not sockets:
            return
        stale: list[WebSocket] = []
        payload = json.dumps(event, default=str)
        for ws in sockets:
            try:
                await ws.send_text(payload)
            except (WebSocketDisconnect, RuntimeError, OSError) as exc:
                logger.debug("social_ws_send_failed", extra={"error": str(exc)})
                stale.append(ws)
        for ws in stale:
            await self.unregister(user_id, ws)

    async def publish_user_event(
        self,
        user_id: uuid.UUID,
        event_type: str,
        payload: dict[str, Any],
    ) -> None:
        envelope = {
            "type": event_type,
            "user_id": str(user_id),
            "origin": INSTANCE_ID,
            "payload": payload,
            "ts": int(time.time() * 1000),
        }
        await self.send_local(user_id, envelope)
        settings = get_settings()
        if not settings.redis_url:
            return
        try:
            client = Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
            try:
                await client.publish(
                    f"skill-passport:social:events:{user_id}",
                    json.dumps(envelope, default=str),
                )
            finally:
                await client.aclose()
        except (RedisError, OSError) as exc:
            logger.debug("social_pubsub_unavailable", extra={"error": str(exc)})
            return


realtime_hub = SocialRealtimeHub()
