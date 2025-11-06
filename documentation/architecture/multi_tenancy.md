# Multi-Tenancy Strategy

This document outlines the chosen strategy for implementing multi-tenancy within the SaaS platform.

## Chosen Strategy: Shared Database, Shared Schema with Discriminator Column

We will employ a multi-tenancy model where all tenants share the same database instance and the same set of tables (schema). Tenant data isolation is achieved by adding a **discriminator column** (e.g., `tenant_id`) to all tenant-specific tables.

**Schema Example (`products` table):**

```sql
CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    tenant_id VARCHAR(50) NOT NULL, -- Discriminator column
    name VARCHAR(255) NOT NULL,
    description TEXT,
    price NUMERIC(10, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    -- Add foreign key constraint if tenants table exists
    -- FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
);

-- Index on tenant_id is crucial for performance
CREATE INDEX idx_products_tenant_id ON products(tenant_id);
```

## Justification

*   **Simplicity:** This is generally the simplest model to implement initially. Schema management is straightforward as there's only one schema to evolve using tools like Alembic.
*   **Cost-Effectiveness:** Resource utilization is efficient as tenants share database resources. It scales well economically for a large number of tenants, especially if many tenants have relatively small datasets.
*   **Onboarding:** Adding new tenants is typically very fast (often just adding an entry to a `tenants` table) without requiring infrastructure changes or schema provisioning.
*   **Cross-Tenant Operations (Internal):** Performing operations or analytics across all tenants (for internal admin purposes) is simpler compared to separate database models.

## Alternatives Considered

*   **Separate Databases:** Each tenant gets their own database instance. Provides the strongest isolation but is expensive, complex to manage (provisioning, backups, migrations per tenant), and makes cross-tenant operations difficult.
*   **Shared Database, Separate Schemas:** Each tenant gets their own schema within a shared database instance (e.g., PostgreSQL schemas). Offers good logical isolation but can complicate schema migrations (applying to all schemas), connection pooling, and managing extensions.

## Implementation Implications

1.  **Database Schema:**
    *   **Mandatory `tenant_id` Column:** All tables containing tenant-specific data *must* include a non-nullable `tenant_id` column.
    *   **Indexing:** The `tenant_id` column must be indexed on all relevant tables to ensure efficient querying and prevent performance degradation as the number of tenants grows.
    *   **Foreign Keys:** Use foreign key constraints referencing a central `tenants` table (if one exists) to maintain integrity.

2.  **Data Access Layer / Queries:**
    *   **Mandatory Filtering:** *Every single database query* accessing tenant-specific data **must** include a `WHERE tenant_id = :current_tenant_id` clause.
    *   **ORM/Query Builder:** Use abstractions (like SQLAlchemy helper functions, repository patterns, or ORM scope managers) to ensure this filtering is applied consistently and automatically wherever possible, reducing the risk of accidental cross-tenant data exposure.
    *   **Security:** Failure to consistently filter by `tenant_id` is a critical security vulnerability.

3.  **API Design:**
    *   **Tenant Context:** The application needs a reliable way to determine the `current_tenant_id` for every incoming request.
    *   **Tenant Resolver Middleware:** Middleware (like `@src/middleware/tenant_resolver.py`) is responsible for extracting the tenant ID from the request (e.g., JWT token claim, HTTP header like `X-Tenant-ID`, subdomain) and making it available, typically via `request.state.tenant_id`.
    *   **Dependencies:** FastAPI dependencies can be used to inject the resolved `tenant_id` into endpoint functions or service layers.

4.  **Testing:**
    *   Extensive testing is required to verify tenant isolation. Tests should specifically attempt to access/modify data belonging to other tenants and ensure these attempts fail appropriately.

## Risks

*   **Data Leakage:** The biggest risk is accidental cross-tenant data access due to missing or incorrect `tenant_id` filtering in queries.
*   **Noisy Neighbor:** A single tenant performing extremely heavy queries *could* potentially impact the performance of shared database resources for other tenants, although this is less likely with proper indexing and potentially mitigated by read replicas for reporting.
*   **Scalability Limits:** While cost-effective initially, a single database instance has ultimate scaling limits. However, modern databases can handle very large datasets and workloads. 