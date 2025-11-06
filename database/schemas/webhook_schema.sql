-- Webhook Schemas v1

-- Assumes tenants table exists and UUID extension is enabled.

-- Webhook Subscriptions Table
CREATE TABLE webhook_subscriptions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    url TEXT NOT NULL, -- Store as TEXT, validation at application layer (HttpUrl)
    -- Store subscribed events as JSONB array for flexibility
    subscribed_events JSONB NOT NULL DEFAULT '[]'::jsonb, 
    -- Secret used for signing outgoing payloads
    secret VARCHAR(255) NOT NULL, -- Store securely generated secret
    status VARCHAR(20) NOT NULL DEFAULT 'active', -- e.g., active, inactive, disabled
    description VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_webhook_subscriptions_tenant_id ON webhook_subscriptions (tenant_id);
CREATE INDEX ix_webhook_subscriptions_status ON webhook_subscriptions (status);
-- Optional: Index on subscribed_events if querying by event type is needed
-- CREATE INDEX ix_webhook_subscriptions_events ON webhook_subscriptions USING GIN (subscribed_events);

COMMENT ON TABLE webhook_subscriptions IS 'Stores tenant configurations for webhook endpoints.';
COMMENT ON COLUMN webhook_subscriptions.url IS 'The HTTPS endpoint URL provided by the tenant.';
COMMENT ON COLUMN webhook_subscriptions.subscribed_events IS 'JSON array of event type strings this webhook listens to.';
COMMENT ON COLUMN webhook_subscriptions.secret IS 'Secret key used to sign outgoing webhook payloads (HMAC-SHA256).';
COMMENT ON COLUMN webhook_subscriptions.status IS 'Indicates if the webhook subscription is active.';


-- Webhook Delivery Logs Table (Append this)
CREATE TABLE webhook_delivery_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    subscription_id UUID NOT NULL REFERENCES webhook_subscriptions(id) ON DELETE CASCADE,
    event_id UUID NOT NULL, -- Unique ID for the specific event occurrence
    event_type VARCHAR(100) NOT NULL, -- e.g., product.created
    delivery_attempt INT NOT NULL DEFAULT 1,
    status_code INT, -- HTTP status code received from the subscriber endpoint
    response_body TEXT, -- Optional: Store partial response body for debugging
    error_message TEXT, -- Store error if delivery failed (e.g., timeout, connection error)
    status VARCHAR(20) NOT NULL, -- e.g., pending, delivered, failed, retrying
    scheduled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), -- When the delivery was first scheduled/attempted
    completed_at TIMESTAMPTZ -- When the delivery succeeded or permanently failed
);

CREATE INDEX ix_webhook_delivery_logs_tenant_id ON webhook_delivery_logs (tenant_id);
CREATE INDEX ix_webhook_delivery_logs_subscription_id ON webhook_delivery_logs (subscription_id);
CREATE INDEX ix_webhook_delivery_logs_event_id ON webhook_delivery_logs (event_id);
CREATE INDEX ix_webhook_delivery_logs_status ON webhook_delivery_logs (status);
CREATE INDEX ix_webhook_delivery_logs_scheduled_at ON webhook_delivery_logs (scheduled_at);

COMMENT ON TABLE webhook_delivery_logs IS 'Logs delivery attempts for individual webhook events.';
COMMENT ON COLUMN webhook_delivery_logs.event_id IS 'Unique identifier for the specific event instance being delivered.';
COMMENT ON COLUMN webhook_delivery_logs.delivery_attempt IS 'The attempt number for this delivery (1 for first, 2 for retry, etc.).';
COMMENT ON COLUMN webhook_delivery_logs.status IS 'Status of this specific delivery attempt.';


-- Trigger for updated_at on webhook_subscriptions (assuming function exists)
-- CREATE TRIGGER set_timestamp_webhook_subscriptions
-- BEFORE UPDATE ON webhook_subscriptions
-- FOR EACH ROW
-- EXECUTE FUNCTION trigger_set_timestamp(); 