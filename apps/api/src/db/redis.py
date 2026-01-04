"""
Redis Connection

Async Redis client for caching and rate limiting.
"""

from typing import Any, Optional

import redis.asyncio as redis

from src.config import settings


class RedisClient:
    """
    Async Redis client wrapper.
    
    Used for:
    - Rate limiting
    - Response caching
    - Session storage
    - Pub/Sub for real-time updates
    """
    
    def __init__(self) -> None:
        self._client: Optional[redis.Redis] = None
    
    @property
    def client(self) -> redis.Redis:
        """Get or create Redis client."""
        if self._client is None:
            self._client = redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
        return self._client
    
    async def ping(self) -> bool:
        """Test Redis connectivity."""
        return await self.client.ping()
    
    async def close(self) -> None:
        """Close Redis connection."""
        if self._client is not None:
            await self._client.close()
            self._client = None
    
    async def get(self, key: str) -> Optional[str]:
        """Get a value from Redis."""
        return await self.client.get(key)
    
    async def set(
        self,
        key: str,
        value: Any,
        ex: Optional[int] = None,
    ) -> None:
        """Set a value in Redis with optional expiration."""
        await self.client.set(key, value, ex=ex)
    
    async def delete(self, key: str) -> None:
        """Delete a key from Redis."""
        await self.client.delete(key)
    
    async def incr(self, key: str) -> int:
        """Increment a counter."""
        return await self.client.incr(key)
    
    async def expire(self, key: str, seconds: int) -> None:
        """Set key expiration."""
        await self.client.expire(key, seconds)
    
    async def publish(self, channel: str, message: str) -> None:
        """Publish a message to a channel."""
        await self.client.publish(channel, message)


# Global Redis client
redis_client = RedisClient()
