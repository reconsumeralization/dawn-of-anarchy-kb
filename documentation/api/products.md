# Product API Endpoints

This document details the API endpoints available for managing products within the system.

**Authentication:** All endpoints require authentication. The user's tenant context is automatically applied based on the authentication token.

**Base URL:** `/api/v1` (Assumed)

---

## Products (`/products`)

### List Products

Retrieves a paginated, filtered, and sorted list of products belonging to the authenticated user's tenant. This endpoint is optimized for performance with tenant-aware caching and database indexing.

*   **Method:** `GET`
*   **URL:** `/products/`
*   **Permissions:** `products:read` (Example)

**Query Parameters:**

| Parameter     | Type    | Required | Default        | Description                                                                  |
|---------------|---------|----------|----------------|------------------------------------------------------------------------------|
| `offset`      | integer | No       | 0              | Number of items to skip for pagination.                                        |
| `limit`       | integer | No       | 20             | Maximum number of items to return (max: 100).                              |
| `category_id` | UUID    | No       | -              | Filter by category ID.                                                         |
| `min_price`   | float   | No       | -              | Filter by minimum price (inclusive).                                         |
| `max_price`   | float   | No       | -              | Filter by maximum price (inclusive).                                         |
| `search_term` | string  | No       | -              | Search term for product name/description/SKU (case-insensitive, partial match). |
| `is_active`   | boolean | No       | -              | Filter by active status.                                                       |
| `sku`         | string  | No       | -              | Filter by exact SKU match. |
| `sort_by`     | string  | No       | `created_at`   | Field to sort by (`created_at`, `updated_at`, `name`, `price`, `sku`).        |
| `sort_order`  | string  | No       | `desc`         | Sort order: `asc` or `desc`.                                                |

**Performance Notes:**

1. **Tenant Isolation:** All queries are automatically scoped to the tenant ID derived from the authenticated user, ensuring both security and query performance (smaller dataset).

2. **Efficient Filtering:**
   * Use `category_id`, `is_active`, and `sku` filters when possible for the best performance
   * `min_price` and `max_price` use indexed ranges
   * `search_term` utilizes full-text or trigram indexes (depending on database)

3. **Pagination Optimization:**
   * Use the `limit` and `offset` parameters for controlled data retrieval
   * For deep pagination (large `offset` values), consider alternatives like cursor-based pagination

4. **Sorting Efficiency:**
   * All `sort_by` fields are indexed (potentially as part of composite indexes)
   * When combined with filters, indexes are designed to support common query patterns

**Successful Response (200 OK):**

```json
{
  "metadata": {
    "offset": 0,
    "limit": 20,
    "total_count": 55,
    "sort_by": "created_at",
    "sort_order": "desc"
  },
  "data": [
    {
      "id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
      "tenant_id": "t1e2n3a4-n5t6-7890-1234-567890tenant", // Belongs to user's tenant
      "name": "Performance Widget",
      "sku": "PERF-WDGT-001",
      "description": "A highly optimized widget.",
      "price": 199.99,
      "stock": 500,
      "category_id": "c1a2t3e4-g5o6-7890-1234-567890category",
      "is_active": true,
      "created_at": "2023-10-27T10:00:00Z",
      "updated_at": "2023-10-27T11:30:00Z"
    }
    // ... other products
  ]
}
```

**Error Responses:**

*   `400 Bad Request`: Invalid query parameters (e.g., `limit` too high, invalid `sort_by`, `min_price` > `max_price`).
*   `401 Unauthorized`: Authentication token missing or invalid.
*   `403 Forbidden`: User does not have `products:read` permission.
*   `500 Internal Server Error`: Unexpected server error.

**Caching:**

This endpoint implements a high-performance caching strategy:

* **Cache Key Generation:** Includes tenant ID and normalized query parameters to ensure tenant isolation
* **Time-To-Live (TTL):** Default 5 minutes, configurable per environment
* **Cache Invalidation:** Occurs automatically when products are created, updated, or deleted within the same tenant
* **Cache Miss Behavior:** On cache miss, database query results are added to the cache before being returned
* **Implementation:** Uses Redis for distributed environments, with fallback options for development

See [Caching Strategy](../features/caching.md) for more details.

---

### Create Product

*   **Method:** `POST`
*   **URL:** `/products/`
*   ... (Details as previously defined) ...

### Get Product by ID

*   **Method:** `GET`
*   **URL:** `/products/{product_id}`
*   ... (Details as previously defined) ...

### Update Product

*   **Method:** `PATCH`
*   **URL:** `/products/{product_id}`
*   ... (Details as previously defined) ...

### Delete Product

*   **Method:** `DELETE`
*   **URL:** `/products/{product_id}`
*   ... (Details as previously defined) ... 