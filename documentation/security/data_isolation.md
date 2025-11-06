# Multi-Tenant Data Isolation Strategy

## Overview

This document outlines our approach to ensuring robust data isolation between tenants in our multi-tenant SaaS platform. Data isolation is a critical security concern in multi-tenant architectures, where multiple customers (tenants) share the same infrastructure, databases, and application instances.

## Data Isolation Principles

Our multi-tenant architecture adheres to the following core principles:

1. **Defense in Depth**: Multiple layers of isolation to prevent unauthorized cross-tenant data access
2. **Least Privilege**: Access to tenant data requires explicit tenant context
3. **Always-On Filtering**: Tenant filtering is mandatory and cannot be bypassed
4. **Verification**: Tenant isolation is regularly tested and validated

## Isolation Architecture

We've implemented a multi-layered approach to tenant data isolation:

### 1. Request-Level Tenant Resolution

The `TenantResolverMiddleware` extracts and validates the tenant context from each incoming request. The tenant ID can be determined from:

- HTTP headers
- Subdomains
- Authentication tokens
- Path parameters (for public API versions)

The resolved tenant ID is attached to the request state and made available throughout the request lifecycle.

### 2. Repository-Level Data Filtering

All database operations go through our repository layer, which enforces tenant filtering:

- The `BaseRepository` class automatically applies tenant filters to all queries
- Every query includes a `tenant_id` filter for tenant-scoped models
- Attempts to bypass tenant filtering trigger security alerts

Example of automatic tenant filtering:

```python
async def get_all(
    self, 
    skip: int = 0, 
    limit: int = 100,
    filters: Optional[Dict[str, Any]] = None
) -> List[ModelType]:
    query = select(self.model)
    
    # Automatically apply tenant filtering if this is a tenant-scoped model
    if self.is_tenant_scoped and self.tenant_id:
        query = query.where(self.model.tenant_id == self.tenant_id)
    
    # Apply additional filters
    # ...
```

### 3. Database Schema Design

Our database schema is designed to enforce tenant isolation:

- Every tenant-specific table includes a mandatory `tenant_id` column
- Foreign key constraints maintain referential integrity within tenant boundaries
- Composite indexes include `tenant_id` to optimize queries with tenant filtering

### 4. Model-Level Tenant Identification

Every database model that contains tenant-specific data includes:

- A non-nullable `tenant_id` column
- The `is_tenant_scoped` attribute for automatic detection of tenant models
- Validation to prevent tenant ID changes after creation

### 5. API Dependency Injection

API endpoints use dependency injection to ensure tenant context is available:

```python
@router.get("/items/")
async def get_items(tenant_id: str = Depends(get_tenant_id)):
    # tenant_id is guaranteed to be present
    # ...
```

The `get_tenant_id` dependency enforces tenant context, preventing tenant-specific endpoints from being accessed without proper tenant identification.

## Implementation Details

### Tenant Resolution Strategy

The tenant resolver uses a pluggable strategy configured via settings:

- `header`: Extract tenant ID from a specific HTTP header
- `subdomain`: Parse tenant ID from the request subdomain
- `token`: Extract tenant ID from the authenticated user token
- `path`: Extract tenant ID from a path parameter (for certain public APIs)

This is configured in the application settings:

```python
# Example settings configuration
tenant:
  resolver_mode: "header"  # or "subdomain", "token", "path"
  header_name: "X-Tenant-ID"  # If using header mode
```

### Repository Pattern with Tenant Isolation

Our `BaseRepository` class provides:

1. Automatic tenant filtering for all database operations
2. Detection of tenant-scoped models vs. global models
3. Prevention of cross-tenant data manipulation
4. Centralized tenant isolation enforcement

Example usage:

```python
class ProductRepository(BaseRepository[Product]):
    """Repository for Product model with tenant isolation."""
    pass

# Create repository with tenant context
repo = ProductRepository(Product, db_session, tenant_id="tenant123")

# All operations will automatically filter by tenant_id
products = await repo.get_all()  # Only returns products for tenant123
```

### Tenant Validation

Tenant IDs are validated before use:

1. Basic validation (format, length)
2. Existence check against tenant table/cache
3. Status check (active, suspended, etc.)

Invalid tenant IDs trigger appropriate exceptions with audit logging.

## Edge Cases and Security Considerations

### Cross-Tenant Operations

Some operations need to work across tenants (e.g., admin functions, analytics). These are handled through:

- Explicit tenant bypassing with special privileges
- Audit logging of all cross-tenant operations
- Separate administrative API endpoints

### Data in Transit

Tenant context is preserved in:

- Background jobs
- Message queues
- Cache keys
- Event payloads

### Caching Strategy

All cache keys include tenant ID prefixes to prevent cache poisoning attacks:

```
cache_key = f"tenant:{tenant_id}:resource:{resource_id}"
```

## Testing and Verification

We validate tenant isolation through:

1. **Unit Tests**: Verify tenant filtering at the repository level
2. **Integration Tests**: Attempt cross-tenant data access
3. **Security Scans**: Regular automated security testing
4. **Manual Penetration Testing**: Periodic attempts to bypass tenant isolation

## Monitoring and Alerting

Security events related to tenant isolation are monitored:

- Attempts to access data without tenant context
- Suspicious cross-tenant operations
- Changes to tenant-related security code

## Conclusion

Our multi-layered approach to tenant isolation provides strong security guarantees in our multi-tenant environment. By enforcing tenant context at multiple levels and employing the repository pattern with automatic filtering, we ensure that tenant data remains properly isolated. 