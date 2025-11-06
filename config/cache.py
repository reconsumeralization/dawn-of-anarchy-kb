"""
Centralized cache configuration and client management.

This module provides:
- Key prefixes for cache regions.
- TTL (time-to-live) configuration for different cache types.
- Unified async cache client interface (Redis or in-memory mock).
- Initialization and shutdown helpers for FastAPI lifespan events.
- Extensible design for future cache backends.

Usage:
    from config.cache import get_cache_client, get_ttl_for, initialize_cache, close_cache
"""

import logging
from typing import Optional, Any, AsyncGenerator, Dict, Union
import redis.asyncio as redis

from .settings import settings

# --- Cache Key Prefixes ---
PRODUCT_LIST_CACHE_PREFIX = "products:list:"
PRODUCT_DETAIL_CACHE_PREFIX = "products:detail:"
REPORT_RESULT_CACHE_PREFIX = "reports:result:"
USER_SESSION_CACHE_PREFIX = "users:session:"
# Add more as needed

# --- TTL Configuration ---
CACHE_TTLS: Dict[str, int] = {
    "product_list": 600,      # 10 minutes
    "product_detail": 3600,   # 1 hour
    "user_session": 86400,    # 1 day
    # Extend as needed
}

def get_ttl_for(cache_type: str) -> int:
    """Return TTL for a cache type, falling back to settings default."""
    ttl = CACHE_TTLS.get(cache_type, settings.cache.default_timeout)
    logger.debug(f"TTL for cache type '{cache_type}': {ttl}s")
    return ttl

# --- Logging Setup ---
logger = logging.getLogger(__name__)

# --- In-Memory Mock Cache Client ---
class MockCacheClient:
    """Async in-memory cache client mimicking Redis interface for development/testing."""
    def __init__(self):
        self._cache: Dict[str, bytes] = {}
        logger.info("Initialized MockCacheClient (In-Memory)")

    async def get(self, key: str) -> Optional[bytes]:
        value = self._cache.get(key)
        if value is not None:
            logger.debug(f"MockCache GET: Found key '{key}'")
            return value
        logger.debug(f"MockCache GET: Key '{key}' not found")
        return None

    async def set(self, key: str, value: Any, ex: Optional[int] = None):
        logger.debug(f"MockCache SET: Key '{key}', TTL: {ex}s (TTL ignored in mock)")
        self._cache[key] = value if isinstance(value, bytes) else str(value).encode('utf-8')

    async def delete(self, *keys: str):
        deleted_count = 0
        for key in keys:
            if key in self._cache:
                del self._cache[key]
                deleted_count += 1
        logger.debug(f"MockCache DELETE: Removed {deleted_count} keys: {keys}")

    async def scan_iter(self, match: str = "*") -> AsyncGenerator[str, None]:
        import re
        # Convert glob to regex
        pattern = "^" + match.replace("*", ".*").replace("?", ".") + "$"
        regex = re.compile(pattern)
        logger.debug(f"MockCache SCAN: Pattern '{match}'")
        for key in list(self._cache.keys()):
            if regex.match(key):
                yield key

    async def close(self):
        logger.debug("MockCache CLOSE: No-op (in-memory)")

    async def ping(self):
        logger.debug("MockCache PING: Pong")
        return True

# --- Global Cache Client Singleton ---
_cache_client_instance: Optional[Union[redis.Redis, MockCacheClient]] = None
_is_connecting = False

def get_cache_client() -> Union[redis.Redis, MockCacheClient]:
    """
    Returns the global cache client instance (Redis or in-memory).
    Raises on misconfiguration.
    """
    global _cache_client_instance, _is_connecting

    if _cache_client_instance is None and not _is_connecting:
        _is_connecting = True
        logger.info(f"Creating global cache client (Type: {settings.cache.type})")
        try:
            if settings.cache.type == "redis":
                if not settings.cache.redis_url:
                    logger.error("CACHE_TYPE is 'redis' but CACHE_REDIS_URL is not set.")
                    raise ValueError("CACHE_REDIS_URL must be set when CACHE_TYPE is 'redis'")
                try:
                    _cache_client_instance = redis.from_url(
                        str(settings.cache.redis_url),
                        encoding="utf-8",
                        decode_responses=False  # Always bytes
                    )
                    logger.info(f"Redis cache client configured: {settings.cache.redis_url.host}")
                except Exception as e:
                    logger.exception("Failed to connect to Redis.")
                    raise ConnectionError(f"Failed to initialize Redis client: {e}")
            elif settings.cache.type == "memory":
                _cache_client_instance = MockCacheClient()
                logger.info("In-memory cache client configured.")
            else:
                logger.error(f"Unsupported CACHE_TYPE: {settings.cache.type}")
                raise ValueError(f"Unsupported CACHE_TYPE: {settings.cache.type}")
        finally:
            _is_connecting = False

    if _cache_client_instance is None:
        logger.error("Cache client instance is None after initialization attempt.")
        raise ConnectionError("Cache client could not be initialized.")

    return _cache_client_instance

# --- Initialization and Shutdown for FastAPI Lifespan ---
async def initialize_cache():
    """
    Initializes the cache connection and performs a health check.
    Should be called on FastAPI startup.
    """
    logger.info("Initializing cache connection...")
    try:
        client = get_cache_client()
        if settings.cache.type == "redis":
            await client.ping()
            logger.info("Redis connection successful (PING successful).")
        elif settings.cache.type == "memory":
            logger.info("Memory cache requires no connection check.")
        logger.info("Cache connection initialized.")
    except Exception as e:
        logger.exception("Cache initialization failed.")
        raise

async def close_cache():
    """
    Closes the cache connection gracefully.
    Should be called on FastAPI shutdown.
    """
    global _cache_client_instance
    if _cache_client_instance:
        logger.info("Closing cache connection...")
        try:
            if hasattr(_cache_client_instance, "close"):
                await _cache_client_instance.close()
            _cache_client_instance = None
            logger.info("Cache connection closed.")
        except Exception as e:
            logger.error(f"Error closing cache connection: {e}", exc_info=True)
    else:
        logger.info("No active cache connection to close.")

# --- Utility: Cache Key Construction ---
def make_cache_key(prefix: str, *parts: Any) -> str:
    """
    Utility to build a cache key with a prefix and arbitrary parts.
    Example: make_cache_key(PRODUCT_DETAIL_CACHE_PREFIX, product_id)
    """
    key = prefix + ":".join(str(p) for p in parts)
    logger.debug(f"Constructed cache key: {key}")
    return key

# --- Example: Cache Usage Helper Functions (for documentation) ---
# These are not required, but show how to use the above API.

async def cache_set(key: str, value: Any, ttl: Optional[int] = None):
    """Set a value in the cache with optional TTL."""
    client = get_cache_client()
    ttl = ttl or settings.cache.default_timeout
    await client.set(key, value, ex=ttl)

async def cache_get(key: str) -> Optional[bytes]:
    """Get a value from the cache."""
    client = get_cache_client()
    return await client.get(key)

async def cache_delete(*keys: str):
    """Delete one or more keys from the cache."""
    client = get_cache_client()
    await client.delete(*keys)

# --- End of cache.py ---
