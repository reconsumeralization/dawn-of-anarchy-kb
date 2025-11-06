-- Authentication and Authorization Schema

-- Enable UUID generation if not already enabled
-- CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Tenant Information (Assuming a tenants table exists elsewhere)
-- CREATE TABLE tenants (
--     id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
--     name VARCHAR(255) NOT NULL,
--     status VARCHAR(50) DEFAULT 'active', -- e.g., active, inactive, suspended
--     created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
--     updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
--     deleted_at TIMESTAMPTZ -- For soft deletes
-- );

-- Permissions Table
CREATE TABLE permissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    resource VARCHAR(100) NOT NULL, -- e.g., 'product', 'order', 'user'
    action VARCHAR(100) NOT NULL, -- e.g., 'create', 'read', 'update', 'delete', 'list', 'approve'
    scope VARCHAR(100) NOT NULL, -- e.g., 'own', 'tenant', 'any', 'department'
    description_key VARCHAR(255), -- Key for localization lookup (e.g., 'perm_product_read_tenant_desc')
    description_default TEXT,     -- Default description if key not found
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ, -- For soft deletes
    UNIQUE (resource, action, scope) -- Ensure unique permission definition
);

COMMENT ON TABLE permissions IS 'Defines granular permissions within the system.';
COMMENT ON COLUMN permissions.resource IS 'The resource the permission applies to (e.g., product, order).';
COMMENT ON COLUMN permissions.action IS 'The action allowed on the resource (e.g., create, read, update).';
COMMENT ON COLUMN permissions.scope IS 'The scope of the permission (e.g., own, tenant, any).';
COMMENT ON COLUMN permissions.description_key IS 'Localization key for the permission description.';
COMMENT ON COLUMN permissions.description_default IS 'Default description text.';

-- Roles Table (Tenant-Specific)
CREATE TABLE roles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL, -- REFERENCES tenants(id) ON DELETE CASCADE, -- FK to tenants table
    name VARCHAR(100) NOT NULL,
    description_key VARCHAR(255), -- Key for localization lookup
    description_default TEXT,
    is_system_role BOOLEAN DEFAULT FALSE, -- Indicates if it's a default system role (less editable)
    parent_role_id UUID NULL, -- REFERENCES roles(id) ON DELETE SET NULL, -- For hierarchical roles (optional)
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ, -- For soft deletes
    UNIQUE (tenant_id, name) -- Role names must be unique within a tenant
);

COMMENT ON TABLE roles IS 'Defines tenant-specific roles composed of permissions.';
COMMENT ON COLUMN roles.tenant_id IS 'Foreign key linking the role to a specific tenant.';
COMMENT ON COLUMN roles.is_system_role IS 'Flag for predefined system roles.';
COMMENT ON COLUMN roles.parent_role_id IS 'Optional foreign key for implementing role hierarchy.';

-- Role Permissions Junction Table
CREATE TABLE role_permissions (
    role_id UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id UUID NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (role_id, permission_id)
);

COMMENT ON TABLE role_permissions IS 'Junction table linking roles to their granted permissions.';

-- Users Table (Tenant-Specific)
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL, -- REFERENCES tenants(id) ON DELETE CASCADE, -- FK to tenants table
    email VARCHAR(255) UNIQUE NOT NULL, -- Must be unique globally
    hashed_password VARCHAR(255) NOT NULL, -- Store Argon2 hash
    full_name VARCHAR(255),
    status VARCHAR(50) DEFAULT 'pending', -- e.g., pending, active, inactive, suspended
    email_verified_at TIMESTAMPTZ NULL,
    mfa_enabled BOOLEAN DEFAULT FALSE,
    mfa_secret VARCHAR(255) NULL, -- Encrypted MFA secret (e.g., for TOTP)
    mfa_backup_codes_hashed TEXT NULL, -- Hashed backup codes
    last_login_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ, -- For soft deletes
    UNIQUE (tenant_id, email) -- Email should be unique within a tenant as well, though globally unique index is stronger
);

COMMENT ON TABLE users IS 'Stores user account information, linked to a tenant.';
COMMENT ON COLUMN users.hashed_password IS 'Stores the Argon2id hash of the user password.';
COMMENT ON COLUMN users.status IS 'Account status (pending, active, inactive, suspended).';
COMMENT ON COLUMN users.mfa_secret IS 'Encrypted secret for Time-based One-Time Password (TOTP).';
COMMENT ON COLUMN users.mfa_backup_codes_hashed IS 'Hashed backup codes for MFA recovery.';

-- User Roles Junction Table (Tenant-Specific)
CREATE TABLE user_roles (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    tenant_id UUID NOT NULL, -- Enforce tenant boundary on the relationship itself
    assigned_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    -- FOREIGN KEY (user_id, tenant_id) REFERENCES users(id, tenant_id), -- Composite FK if needed
    -- FOREIGN KEY (role_id, tenant_id) REFERENCES roles(id, tenant_id), -- Composite FK if needed
    PRIMARY KEY (user_id, role_id)
);

-- Add constraint to ensure user and role belong to the same tenant
-- This requires a function or trigger usually, or rely on application logic
-- Example (Conceptual - needs function implementation):
-- ALTER TABLE user_roles ADD CONSTRAINT check_user_role_tenant CHECK (check_tenant_match(user_id, role_id));

COMMENT ON TABLE user_roles IS 'Junction table linking users to their assigned roles within a tenant.';
COMMENT ON COLUMN user_roles.tenant_id IS 'Denormalized tenant_id to potentially help enforce cross-tenant assignment prevention.';

-- API Keys Table (Tenant/User Specific)
CREATE TABLE api_keys (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL, -- REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID NULL, -- REFERENCES users(id) ON DELETE SET NULL, -- Optional: Link key to a specific user
    name VARCHAR(100) NOT NULL, -- User-friendly name for the key
    key_prefix VARCHAR(8) NOT NULL UNIQUE, -- Short, unique prefix for easy identification (e.g., sk_live_)
    hashed_key VARCHAR(255) NOT NULL, -- Hash of the actual API key (only show raw key once on creation)
    scopes TEXT[] NULL, -- Array of permission strings or role names associated with the key
    expires_at TIMESTAMPTZ NULL, -- Optional expiration date
    last_used_at TIMESTAMPTZ NULL,
    status VARCHAR(50) DEFAULT 'active', -- e.g., active, revoked
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ, -- For soft deletes (revocation)
    UNIQUE (tenant_id, name) -- Key names should be unique within a tenant
);

CREATE INDEX idx_api_keys_key_prefix ON api_keys(key_prefix);
CREATE INDEX idx_api_keys_tenant_id ON api_keys(tenant_id);
CREATE INDEX idx_api_keys_user_id ON api_keys(user_id);

COMMENT ON TABLE api_keys IS 'Stores API keys for programmatic access.';
COMMENT ON COLUMN api_keys.user_id IS 'Optional link to the user who created/owns the key.';
COMMENT ON COLUMN api_keys.key_prefix IS 'Short unique prefix shown to users (e.g., sk_test_).';
COMMENT ON COLUMN api_keys.hashed_key IS 'Hash (e.g., SHA256 or Argon2) of the secret API key token.';
COMMENT ON COLUMN api_keys.scopes IS 'Permissions/roles granted to this key.';
COMMENT ON COLUMN api_keys.status IS 'Status of the key (active, revoked).';

-- OAuth2 Clients Table (Tenant-Specific)
CREATE TABLE oauth_clients (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL, -- REFERENCES tenants(id) ON DELETE CASCADE,
    client_name VARCHAR(100) NOT NULL,
    client_id VARCHAR(100) UNIQUE NOT NULL, -- Public client identifier
    hashed_client_secret VARCHAR(255) NULL, -- Hashed secret for confidential clients
    redirect_uris TEXT[] NULL, -- Array of allowed redirect URIs
    allowed_grant_types TEXT[] NOT NULL, -- e.g., ['authorization_code', 'refresh_token', 'client_credentials']
    allowed_scopes TEXT[] NULL, -- Scopes this client can request
    pkce_required BOOLEAN DEFAULT TRUE, -- Proof Key for Code Exchange (PKCE)
    token_lifespan_seconds INTEGER DEFAULT 3600, -- Access token lifetime
    refresh_token_lifespan_seconds INTEGER DEFAULT 86400, -- Refresh token lifetime
    secret_expires_at TIMESTAMPTZ NULL, -- For client secret rotation
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ, -- For soft deletes
    UNIQUE (tenant_id, client_name)
);

CREATE INDEX idx_oauth_clients_client_id ON oauth_clients(client_id);
CREATE INDEX idx_oauth_clients_tenant_id ON oauth_clients(tenant_id);

COMMENT ON TABLE oauth_clients IS 'Stores information about registered OAuth2 client applications.';
COMMENT ON COLUMN oauth_clients.hashed_client_secret IS 'Hashed secret for confidential clients (e.g., using Argon2).';
COMMENT ON COLUMN oauth_clients.pkce_required IS 'Whether PKCE flow is mandatory for this client.';

-- OAuth2 Authorization Codes Table (Temporary)
CREATE TABLE oauth_authorization_codes (
    code_hash VARCHAR(128) PRIMARY KEY, -- Hash of the authorization code
    client_id VARCHAR(100) NOT NULL, -- REFERENCES oauth_clients(client_id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tenant_id UUID NOT NULL, -- REFERENCES tenants(id) ON DELETE CASCADE,
    redirect_uri TEXT NOT NULL,
    scopes TEXT[] NULL,
    code_challenge VARCHAR(128) NULL, -- PKCE code challenge
    code_challenge_method VARCHAR(10) NULL, -- PKCE method (e.g., 'S256')
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_oauth_auth_codes_expires ON oauth_authorization_codes(expires_at);

COMMENT ON TABLE oauth_authorization_codes IS 'Stores temporary OAuth2 authorization codes.';
COMMENT ON COLUMN oauth_authorization_codes.code_hash IS 'Hash of the authorization code itself.';

-- OAuth2 Refresh Tokens Table
CREATE TABLE oauth_refresh_tokens (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    token_hash VARCHAR(128) UNIQUE NOT NULL, -- Hash of the refresh token
    client_id VARCHAR(100) NOT NULL, -- REFERENCES oauth_clients(client_id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tenant_id UUID NOT NULL, -- REFERENCES tenants(id) ON DELETE CASCADE,
    scopes TEXT[] NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    last_used_at TIMESTAMPTZ NULL,
    revoked_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_oauth_refresh_tokens_expires ON oauth_refresh_tokens(expires_at);
CREATE INDEX idx_oauth_refresh_tokens_user_client ON oauth_refresh_tokens(user_id, client_id);

COMMENT ON TABLE oauth_refresh_tokens IS 'Stores OAuth2 refresh tokens.';
COMMENT ON COLUMN oauth_refresh_tokens.token_hash IS 'Hash of the refresh token itself.';

-- Server-Side Sessions Table
CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(), -- Session ID
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tenant_id UUID NOT NULL, -- REFERENCES tenants(id) ON DELETE CASCADE,
    ip_address INET NULL,
    user_agent TEXT NULL,
    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    revoked_at TIMESTAMPTZ NULL
);

CREATE INDEX idx_sessions_user_id ON sessions(user_id);
CREATE INDEX idx_sessions_expires_at ON sessions(expires_at);
CREATE INDEX idx_sessions_last_activity_at ON sessions(last_activity_at);

COMMENT ON TABLE sessions IS 'Stores server-side session information.';
COMMENT ON COLUMN sessions.id IS 'The unique session identifier.';
COMMENT ON COLUMN sessions.last_activity_at IS 'Timestamp of the last user activity in this session.';
COMMENT ON COLUMN sessions.expires_at IS 'Absolute expiration time for the session.';


-- Audit Log Trigger Function (Example - Implementation depends on specific needs)
-- CREATE OR REPLACE FUNCTION update_updated_at_column()
-- RETURNS TRIGGER AS $$
-- BEGIN
--    NEW.updated_at = now();
--    RETURN NEW;
-- END;
-- $$ language 'plpgsql';

-- Apply trigger to tables
-- CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
-- CREATE TRIGGER update_roles_updated_at BEFORE UPDATE ON roles FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
-- ... etc. for other tables ... 