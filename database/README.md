# Database Strategy & Management

This directory contains database-related assets, including schema definitions and migrations.

## Schema Strategy

*   **Technology:** PostgreSQL (Version 14+ recommended).
*   **Approach:** Single database, shared schema with a `tenant_id` discriminator column on all tenant-specific tables (See [Multi-Tenancy Strategy](documentation/architecture/multi_tenancy.md)).
*   **Schema Definitions:** Base table structures defined in `.sql` files within the `schemas/` subdirectory for clarity and initial setup. These are a reference; Alembic migrations are the source of truth for schema changes over time.
*   **Object Relational Mapper (ORM):** While base schemas are SQL, the application primarily interacts with the database via SQLAlchemy (likely using SQLAlchemy Core or potentially the ORM for defining models linked to tables). Pydantic models are used for API data validation and serialization.

## Naming Conventions

*   **Tables:** `plural`, `snake_case` (e.g., `users`, `products`, `tenant_api_keys`).
*   **Columns:** `snake_case` (e.g., `id`, `tenant_id`, `created_at`, `display_name`).
*   **Primary Keys:** `id`.
*   **Foreign Keys:** `{referenced_table_singular}_id` (e.g., `user_id`, `product_id`).
*   **Indexes:** `idx_{table_name}_{column_names}` (e.g., `idx_products_tenant_id`, `idx_users_email_tenant_id`).
*   **Constraints:** `{table_name}_{column_names}_{constraint_type}` (e.g., `products_tenant_id_fk`, `users_email_key`).

## Primary Key Strategy

*   **Type:** `UUID` is strongly recommended for primary keys (`id` columns) in distributed systems or multi-tenant environments to avoid collisions and simplify replication/federation if ever needed. Auto-incrementing integers (`SERIAL` or `IDENTITY`) are acceptable for simpler setups but UUIDs provide better future-proofing.
    *   *Note: Existing schemas use SERIAL/INTEGER. Consider migrating to UUIDs for new tables or during a major refactor.* Use `uuid-ossp` extension in PostgreSQL for generating UUIDs (`default uuid_generate_v4()`).

## Foreign Key Strategy

*   Use foreign key constraints to enforce relational integrity where appropriate.
*   Define `ON DELETE` behavior explicitly (e.g., `CASCADE`, `SET NULL`, `RESTRICT`). `CASCADE` should be used cautiously.

## Indexing Philosophy

*   **Primary Keys:** Automatically indexed.
*   **Foreign Keys:** Index all foreign key columns.
*   **Discriminator Column:** Index the `tenant_id` column on *all* tenant-specific tables. Composite indexes including `tenant_id` are often beneficial (e.g., `(tenant_id, email)` on a `users` table).
*   **Query Performance:** Add indexes to columns frequently used in `WHERE` clauses, `JOIN` conditions, and `ORDER BY` clauses based on query analysis (`EXPLAIN ANALYZE`). Avoid over-indexing.
*   **Uniqueness:** Use unique indexes/constraints where applicable (e.g., `(tenant_id, email)`).

## Migrations

*   **Tool:** Alembic
*   **Configuration:** `alembic.ini` and `env.py` in this directory.
*   **Workflow:**
    1.  Modify SQLAlchemy models (if using ORM autogenerate) or define changes.
    2.  Generate migration script: `alembic revision --autogenerate -m "Description of change"` (requires `target_metadata` in `env.py` to be set up correctly).
    3.  Review and edit the generated migration script in `database/migrations/versions/`.
    4.  Apply migrations: `alembic upgrade head`.
*   **Deployment:** Migrations are run automatically as part of the deployment pipeline *before* the application code is updated. See [@documentation/ops/database_migrations.md](documentation/ops/database_migrations.md).

## Contents

*   `schemas/`: Contains `.sql` files defining the baseline table structures.
*   `migrations/`: Contains Alembic version scripts.
*   `alembic.ini`: Alembic configuration file.
*   `env.py`: Alembic environment script for running migrations. 