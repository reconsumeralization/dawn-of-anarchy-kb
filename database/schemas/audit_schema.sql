-- Audit Log Schema v1

-- Assumes tenants table exists (optional FK), users table exists (optional FK)
-- Assumes UUID extension is enabled.

CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event_type VARCHAR(100) NOT NULL, -- Matches AuditEventType enum values
    status VARCHAR(20) NOT NULL, -- Matches AuditLogStatus enum values (success, failure)
    
    -- Contextual Information (Indexed for searching)
    tenant_id UUID, -- Nullable if event is system-level
    user_id UUID, -- Nullable if action is by system or unauthenticated
    actor_info VARCHAR(255), -- User email, system process, API key prefix
    source_ip INET, -- Store IP address
    trace_id VARCHAR(100), -- Correlation ID
    
    -- Target Resource Information (Optional & Indexed)
    target_resource_type VARCHAR(100),
    target_resource_id VARCHAR(255),
    
    -- Change Data (Optional - stored as JSON)
    -- Use JSONB for better indexing/querying capabilities in PostgreSQL
    old_value JSONB,
    new_value JSONB,
    
    -- Additional Details
    details TEXT,
    failure_reason TEXT,

    -- Optional Foreign Keys (Consider implications of deleting users/tenants)
    -- FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE SET NULL,
    -- FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- === Indexes ===
-- Primary query patterns often involve time range, event type, tenant, user, or target resource.

CREATE INDEX ix_audit_logs_timestamp ON audit_logs (timestamp DESC); -- Most recent first is common
CREATE INDEX ix_audit_logs_event_type ON audit_logs (event_type);
CREATE INDEX ix_audit_logs_tenant_id ON audit_logs (tenant_id) WHERE tenant_id IS NOT NULL;
CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id) WHERE user_id IS NOT NULL;
CREATE INDEX ix_audit_logs_actor_info ON audit_logs (actor_info);
CREATE INDEX ix_audit_logs_target_resource ON audit_logs (target_resource_type, target_resource_id) WHERE target_resource_id IS NOT NULL;
CREATE INDEX ix_audit_logs_trace_id ON audit_logs (trace_id) WHERE trace_id IS NOT NULL;

-- Optional: Indexes for JSONB data (if querying old/new values is needed often)
-- CREATE INDEX ix_audit_logs_old_value_gin ON audit_logs USING GIN (old_value);
-- CREATE INDEX ix_audit_logs_new_value_gin ON audit_logs USING GIN (new_value);

COMMENT ON TABLE audit_logs IS 'Stores immutable records of significant actions within the system.';
COMMENT ON COLUMN audit_logs.actor_info IS 'Identifier for who/what performed the action (user email, system, API key).';
COMMENT ON COLUMN audit_logs.target_resource_id IS 'Identifier (usually UUID or unique string) of the resource affected.';
COMMENT ON COLUMN audit_logs.old_value IS 'JSON representation of resource state before the change.';
COMMENT ON COLUMN audit_logs.new_value IS 'JSON representation of resource state after the change.'; 