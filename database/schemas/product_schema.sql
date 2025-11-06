-- Product Schema v1

-- Tenants table assumed to exist from auth_schema.sql
-- Ensure UUID extension is enabled (assumed from auth_schema.sql)
-- CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Categories Table
CREATE TABLE categories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    parent_category_id UUID REFERENCES categories(id) ON DELETE SET NULL, -- For hierarchical categories
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at TIMESTAMPTZ, -- Soft delete

    CONSTRAINT uix_categories_tenant_id_name UNIQUE (tenant_id, name) DEFERRABLE INITIALLY DEFERRED
);
CREATE INDEX ix_categories_tenant_id ON categories (tenant_id);
CREATE INDEX ix_categories_parent_id ON categories (parent_category_id);
CREATE INDEX ix_categories_deleted_at ON categories (deleted_at);
COMMENT ON TABLE categories IS 'Stores product categories, scoped by tenant.';


-- Products Table
CREATE TABLE products (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    category_id UUID REFERENCES categories(id) ON DELETE SET NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    sku VARCHAR(100), -- Stock Keeping Unit
    -- Using NUMERIC for price for precision
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    -- Add other product attributes as needed: weight, dimensions, attributes (JSONB?), etc.
    -- attributes JSONB DEFAULT '{}'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE, -- Allows disabling product without deleting
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at TIMESTAMPTZ, -- Soft delete

    -- SKU should be unique within a tenant, allowing NULL SKUs if desired
    CONSTRAINT uix_products_tenant_id_sku UNIQUE (tenant_id, sku) DEFERRABLE INITIALLY DEFERRED
);

-- Indexes for common lookups and filtering
CREATE INDEX ix_products_tenant_id ON products (tenant_id);
CREATE INDEX ix_products_category_id ON products (category_id);
CREATE INDEX ix_products_is_active ON products (is_active);
CREATE INDEX ix_products_deleted_at ON products (deleted_at);
CREATE INDEX ix_products_name ON products (name); -- For searching/sorting by name
CREATE INDEX ix_products_price ON products (price); -- For filtering/sorting by price
CREATE INDEX ix_products_created_at ON products (created_at); -- For sorting by creation date
CREATE INDEX ix_products_tenant_id_sku ON products (tenant_id, sku) WHERE sku IS NOT NULL; -- Index for unique constraint, ignoring NULLs

COMMENT ON TABLE products IS 'Stores product information, scoped by tenant.';
COMMENT ON COLUMN products.sku IS 'Stock Keeping Unit - unique per tenant if not NULL.';
COMMENT ON COLUMN products.price IS 'Price in the major currency unit (e.g., USD, EUR).';
COMMENT ON COLUMN products.is_active IS 'Whether the product is available for listing/purchase.';

-- Optional: Full-text search index
-- CREATE INDEX ix_products_fts ON products USING gin(to_tsvector('english', name || ' ' || description || ' ' || sku));

-- Trigger for updated_at (assuming trigger function `trigger_set_timestamp` exists from auth_schema.sql or common definitions)
-- CREATE TRIGGER set_timestamp_products
-- BEFORE UPDATE ON products
-- FOR EACH ROW
-- EXECUTE FUNCTION trigger_set_timestamp();

-- CREATE TRIGGER set_timestamp_categories
-- BEFORE UPDATE ON categories
-- FOR EACH ROW
-- EXECUTE FUNCTION trigger_set_timestamp();

-- === Indexes for Performance ===

-- Core index for tenant isolation and basic sorting/lookup
CREATE INDEX idx_products_tenant_created ON products (tenant_id, created_at DESC);

-- Index for filtering by category within a tenant
CREATE INDEX idx_products_tenant_category ON products (tenant_id, category_id);

-- Index for filtering by active status and sorting by name within a tenant
CREATE INDEX idx_products_tenant_active_name ON products (tenant_id, is_active, name);

-- Index for filtering by price range within a tenant
-- Note: Range queries on price might benefit, depending on distribution and query patterns.
-- Consider if price filtering is very common and selective.
CREATE INDEX idx_products_tenant_price ON products (tenant_id, price);

-- Index for sorting by SKU within a tenant (if common)
CREATE INDEX idx_products_tenant_sku ON products (tenant_id, sku);

-- Optional: Index for Full-Text Search (Example for PostgreSQL)
-- Requires setting up tsvector columns and potentially triggers
-- CREATE INDEX idx_products_fts ON products USING GIN (to_tsvector('english', name || ' ' || description || ' ' || sku));

-- Index on categories for faster lookups
CREATE INDEX idx_categories_tenant ON categories (tenant_id);

-- Add other indexes based on specific query patterns observed in production. 