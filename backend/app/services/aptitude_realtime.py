"""Real-time WebSocket hub for Aptitude Arena matches backed by Redis Pub/Sub."""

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
ARENA_INSTANCE_ID = uuid.uuid4().hex


class ArenaRealtimeHub:
    def __init__(self) -> None:
        self._match_sockets: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)

    async def register(self, match_id: uuid.UUID, websocket: WebSocket) -> None:
        self._match_sockets[match_id].add(websocket)

    async def unregister(self, match_id: uuid.UUID, websocket: WebSocket) -> None:
        sockets = self._match_sockets.get(match_id)
        if sockets and websocket in sockets:
            sockets.remove(websocket)
        if sockets is not None and not sockets:
            self._match_sockets.pop(match_id, None)

    async def broadcast_local(self, match_id: uuid.UUID, envelope: dict[str, Any]) -> None:
        sockets = list(self._match_sockets.get(match_id, set()))
        if not sockets:
            return
        payload = json.dumps(envelope, default=str)
        stale: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_text(payload)
            except (WebSocketDisconnect, RuntimeError, OSError):
                stale.append(ws)
        for ws in stale:
            await self.unregister(match_id, ws)

    async def publish_match_event(
        self, match_id: uuid.UUID, event_type: str, payload: dict[str, Any]
    ) -> None:
        envelope = {
            "event_id": uuid.uuid4().hex,
            "type": event_type,
            "match_id": str(match_id),
            "origin": ARENA_INSTANCE_ID,
            "payload": payload,
            "ts": int(time.time() * 1000),
        }
        await self.broadcast_local(match_id, envelope)
        settings = get_settings()
        if not settings.redis_url:
            return
        try:
            client = Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
            try:
                await client.publish(
                    f"skill-passport:arena:match:{match_id}",
                    json.dumps(envelope, default=str),
                )
            finally:
                await client.aclose()
        except (RedisError, OSError) as exc:
            logger.debug("arena_pubsub_unavailable", extra={"error": str(exc)})


arena_hub = ArenaRealtimeHub()
