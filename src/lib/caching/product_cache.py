import logging
import json
import hashlib
from typing import List, Optional, Dict, Any
from uuid import UUID

# Assuming models and cache client setup exist
from src.models.product import ProductRead # For type hinting
from config.cache import get_cache_client, get_ttl_for # Import config
# from redis.asyncio import Redis # If using type hints heavily

logger = logging.getLogger(__name__)

CACHE_TYPE = "product_list"

def _generate_product_list_key(tenant_id: UUID, params: Dict[str, Any]) -> str:
    """
    Generates a consistent cache key for product lists based on tenant and query parameters.

    Args:
        tenant_id: The UUID of the tenant.
        params: A dictionary containing validated & sanitized query parameters
                (skip, limit, sort_by, sort_order, filters dict).

    Returns:
        A string cache key.
    """
    # Create a stable representation of the parameters
    # Sort dictionary keys in filters to ensure consistency
    stable_params = {
        "skip": params.get('skip'),
        "limit": params.get('limit'),
        "sort_by": params.get('sort_by'),
        "sort_order": params.get('sort_order'),
        "filters": sorted(params.get('filters', {}).items())
    }
    params_json = json.dumps(stable_params, sort_keys=True, default=str) # Use default=str for UUIDs etc.
    params_hash = hashlib.md5(params_json.encode('utf-8')).hexdigest()

    key = f"tenant::{tenant_id}:products:list::{params_hash}"
    logger.debug(f"Generated cache key: {key} for params: {params_json}")
    return key

async def get_cached_product_list(tenant_id: UUID, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Attempts to retrieve a cached product list result.

    Args:
        tenant_id: The tenant's UUID.
        params: Dictionary of validated query parameters.

    Returns:
        A dictionary containing the cached data (including metadata and product list)
        or None if not found or cache error.
    """
    cache_key = _generate_product_list_key(tenant_id, params)
    try:
        client = get_cache_client() # Get configured client
        cached_data = await client.get(cache_key)
        if cached_data:
            logger.info(f"Cache HIT for key: {cache_key}")
            # Deserialize the data (assuming it includes metadata and product list)
            result = json.loads(cached_data)
            # Optional: Validate structure or re-hydrate Pydantic models here if needed
            return result
        else:
            logger.info(f"Cache MISS for key: {cache_key}")
            return None
    except Exception as e:
        logger.error(f"Cache GET error for key {cache_key}: {e}", exc_info=True)
        return None # Fail safe: treat cache error as a miss

async def set_cached_product_list(tenant_id: UUID, params: Dict[str, Any], result: Dict[str, Any]):
    """
    Stores a product list result in the cache.

    Args:
        tenant_id: The tenant's UUID.
        params: Dictionary of validated query parameters used to generate the result.
        result: The dictionary containing the data to cache (metadata + product list).
    """
    cache_key = _generate_product_list_key(tenant_id, params)
    ttl = get_ttl_for(CACHE_TYPE)
    try:
        client = get_cache_client()
        # Serialize the entire result structure
        data_to_cache = json.dumps(result, default=str)
        await client.set(cache_key, data_to_cache, ex=ttl)
        logger.info(f"Cache SET for key: {cache_key} with TTL: {ttl}s")
    except Exception as e:
        logger.error(f"Cache SET error for key {cache_key}: {e}", exc_info=True)
        # Log error but don't fail the request

async def invalidate_product_cache_for_tenant(tenant_id: UUID):
    """
    Invalidates *all* product list caches for a specific tenant.
    This is a broad approach; more granular invalidation might be needed.

    Args:
        tenant_id: The tenant's UUID.
    """
    try:
        client = get_cache_client()
        # Use SCAN to find keys matching the pattern for the tenant
        # WARNING: SCAN in production requires careful handling (batching, cursor management)
        # and might still impact performance on large key spaces.
        pattern = f"tenant::{tenant_id}:products:list::*"
        logger.warning(f"Invalidating product list cache for tenant {tenant_id} (pattern: {pattern})")
        keys_to_delete = []
        async for key in client.scan_iter(match=pattern):
            keys_to_delete.append(key)

        if keys_to_delete:
            await client.delete(*keys_to_delete)
            logger.info(f"Invalidated {len(keys_to_delete)} product list cache keys for tenant {tenant_id}")
        else:
            logger.info(f"No product list cache keys found to invalidate for tenant {tenant_id}")

    except Exception as e:
        logger.error(f"Cache INVALIDATION error for tenant {tenant_id}: {e}", exc_info=True)

# --- Considerations for Invalidation ---
# - Call invalidate_product_cache_for_tenant after POST, PATCH, DELETE operations on products for that tenant.
# - Granular invalidation: If possible, only invalidate caches affected by the specific change.
#   This requires more complex logic (e.g., tracking which cache keys contain which product IDs or categories).
# - Tag-based invalidation: Some cache systems support tagging keys (e.g., tag all keys for tenant X with `tenant:X`).
#   This allows invalidating all keys with a specific tag more efficiently than SCAN. 