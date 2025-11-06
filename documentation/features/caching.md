# Caching Strategy

This document outlines the caching mechanisms employed in the application to enhance performance and reduce load on backend services.

## General Principles

*   **Cache Client:** Configured via `@config/cache.py` (currently using a mock in-memory cache, intended to be Redis/Memcached in production).
*   **Tenant Isolation:** Cache keys MUST incorporate the `tenant_id` to ensure data segregation between tenants.
*   **Default TTL:** A default Time-To-Live (TTL) is applied unless overridden for specific cache types (see `@config/cache.py`).
*   **Error Handling:** Cache operations (GET, SET, DELETE) should generally fail safe. A cache miss or error should trigger fetching data from the source (database), not fail the user request.

## Product List Caching (`GET /products`)

*   **Library:** `@src/lib/caching/product_cache.py`
*   **Goal:** Cache the results of product list queries to avoid redundant database lookups for identical requests.
*   **Cache Key Generation (`_generate_product_list_key`):**
    *   Includes `tenant_id`.
    *   Includes a hash of a stable representation of all filter, sort, and pagination parameters (`skip`, `limit`, `sort_by`, `sort_order`, `filters`). This ensures that different query variations have distinct cache entries.
    *   Example Key Format: `tenant::{tenant_id}:products:list::{params_hash}`
*   **Cached Data:** The entire response structure (including `metadata` and the `data` list) is serialized (JSON) and stored.
*   **TTL:** Configured specifically for `product_list` in `@config/cache.py` (e.g., 10 minutes).
*   **Invalidation (`invalidate_product_cache_for_tenant`):**
    *   Triggered after any `POST`, `PATCH`, or `DELETE` operation on products within a specific tenant.
    *   Current Implementation: Uses a pattern match (e.g., Redis SCAN) to find and delete all keys matching `tenant::{tenant_id}:products:list::*`.
    *   **Note:** This is a broad invalidation strategy. For high-traffic systems, more granular or tag-based invalidation might be necessary to avoid excessive cache clearing.

## Product Detail Caching (`GET /products/{product_id}`)

*   **Library:** (To be implemented, potentially in `@src/lib/caching/product_cache.py` or a dedicated module)
*   **Goal:** Cache individual product details.
*   **Cache Key:** Should include `tenant_id` and `product_id`.
    *   Example Key Format: `tenant::{tenant_id}:products:detail::{product_id}`
*   **TTL:** Configured specifically for `product_detail` (e.g., 1 hour).
*   **Invalidation:** Triggered after a `PATCH` or `DELETE` operation on the specific `product_id` for that `tenant_id`. Can be more targeted than list invalidation.

## Other Potential Caching Areas

*   User sessions / Authentication details
*   Configuration settings
*   Permissions / Roles
*   Category lists

## Future Considerations

*   **Granular Invalidation:** Implement more precise cache invalidation (e.g., only clear list caches affected by a specific product change).
*   **Tag-Based Invalidation:** Leverage cache features (like Redis tags) for efficient invalidation without SCAN.
*   **Cache Warming:** Pre-populate caches for commonly accessed data.
*   **Circuit Breaking:** Implement mechanisms to disable cache temporarily if the cache store becomes unresponsive. 