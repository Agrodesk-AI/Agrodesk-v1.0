"""Lightweight Redis pub/sub for real-time inbox notifications."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import redis.asyncio as aioredis

from app.core.config import settings

logger = logging.getLogger(__name__)

_pool: aioredis.ConnectionPool | None = None


def _get_pool() -> aioredis.ConnectionPool:
    global _pool
    if _pool is None:
        _pool = aioredis.ConnectionPool.from_url(settings.redis_url, decode_responses=True)
    return _pool


async def publish(channel: str, message: str) -> int:
    """Publish a message to a Redis channel. Returns subscriber count."""
    r = aioredis.Redis(connection_pool=_get_pool())
    try:
        return await r.publish(channel, message)
    except Exception:
        logger.warning("pubsub publish failed on %s", channel, exc_info=True)
        return 0


@asynccontextmanager
async def subscribe(channel: str) -> AsyncIterator[asyncio.Queue[str]]:
    """Subscribe to a Redis channel; yields a queue that receives messages."""
    r = aioredis.Redis(connection_pool=_get_pool())
    ps = r.pubsub()
    queue: asyncio.Queue[str] = asyncio.Queue()

    async def _reader() -> None:
        try:
            async for msg in ps.listen():
                if msg["type"] == "message":
                    await queue.put(msg["data"])
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.warning("pubsub reader error on %s", channel, exc_info=True)

    await ps.subscribe(channel)
    task = asyncio.create_task(_reader())
    try:
        yield queue
    finally:
        task.cancel()
        await ps.unsubscribe(channel)
        await ps.close()


def inbox_channel(dealer_id: str) -> str:
    """Redis channel name for a dealer's inbox events."""
    return f"inbox:{dealer_id}"


async def notify_inbox(dealer_id: str, event: str = "refresh") -> None:
    """Broadcast an inbox event to all WS clients for this dealer."""
    await publish(inbox_channel(dealer_id), event)
