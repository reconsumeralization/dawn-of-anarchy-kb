-- Payment Schema v1

-- Assumes tenants table exists and UUID extension is enabled.

-- Payment Intents Table
CREATE TABLE payment_intents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    gateway VARCHAR(50) NOT NULL, -- e.g., 'stripe', 'paypal'
    gateway_intent_id VARCHAR(255) NOT NULL, -- The ID from the payment provider
    gateway_customer_id VARCHAR(255), -- Optional customer ID from the provider
    amount BIGINT NOT NULL, -- Store amount in smallest currency unit (e.g., cents)
    currency VARCHAR(3) NOT NULL, -- ISO 4217 currency code
    status VARCHAR(50) NOT NULL, -- e.g., 'requires_payment_method', 'succeeded', 'failed'
    metadata JSONB, -- Store additional info sent to/from gateway
    gateway_charge_id VARCHAR(255), -- Store the successful charge/transaction ID if applicable
    last_payment_error JSONB, -- Store details of the last error from the gateway
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uix_payment_intents_tenant_gateway_intent UNIQUE (tenant_id, gateway, gateway_intent_id)
);

CREATE INDEX ix_payment_intents_tenant_id ON payment_intents (tenant_id);
CREATE INDEX ix_payment_intents_gateway_intent_id ON payment_intents (gateway_intent_id);
CREATE INDEX ix_payment_intents_gateway_customer_id ON payment_intents (gateway_customer_id);
CREATE INDEX ix_payment_intents_status ON payment_intents (status);
CREATE INDEX ix_payment_intents_created_at ON payment_intents (created_at);

COMMENT ON TABLE payment_intents IS 'Stores payment intent records initiated via payment gateways.';
COMMENT ON COLUMN payment_intents.amount IS 'Amount in smallest currency unit (e.g., cents).';
COMMENT ON COLUMN payment_intents.status IS 'Current status of the payment intent.';
COMMENT ON COLUMN payment_intents.gateway_intent_id IS 'Unique ID for the intent provided by the payment gateway.';

-- Payment Transaction Log Table
CREATE TABLE payment_transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    payment_intent_id UUID REFERENCES payment_intents(id) ON DELETE SET NULL, -- Link to our intent
    gateway VARCHAR(50) NOT NULL,
    gateway_event_id VARCHAR(255), -- Optional: ID of the webhook event (e.g., evt_xxx)
    gateway_transaction_id VARCHAR(255), -- Optional: ID of the specific transaction (e.g., ch_xxx, re_xxx)
    transaction_type VARCHAR(50) NOT NULL, -- e.g., 'intent_created', 'charge', 'refund', 'gateway_event'
    amount BIGINT, -- Amount related to this specific transaction (e.g., refund amount)
    currency VARCHAR(3), -- ISO 4217 currency code for the transaction amount
    status VARCHAR(100) NOT NULL, -- Status related to this transaction (can be gateway-specific)
    raw_event_data JSONB, -- Store the raw webhook payload or API response for auditing
    notes TEXT, -- Internal notes if needed
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_payment_transactions_tenant_id ON payment_transactions (tenant_id);
CREATE INDEX ix_payment_transactions_payment_intent_id ON payment_transactions (payment_intent_id);
CREATE INDEX ix_payment_transactions_gateway_event_id ON payment_transactions (gateway_event_id);
CREATE INDEX ix_payment_transactions_gateway_transaction_id ON payment_transactions (gateway_transaction_id);
CREATE INDEX ix_payment_transactions_transaction_type ON payment_transactions (transaction_type);
CREATE INDEX ix_payment_transactions_created_at ON payment_transactions (created_at);

COMMENT ON TABLE payment_transactions IS 'Logs individual payment-related events and transactions, often populated via webhooks.';
COMMENT ON COLUMN payment_transactions.gateway_event_id IS 'Unique ID for the event provided by the gateway (e.g., Stripe Event ID).';
COMMENT ON COLUMN payment_transactions.gateway_transaction_id IS 'Unique ID for the specific transaction (Charge, Refund, etc.) from the gateway.';
COMMENT ON COLUMN payment_transactions.amount IS 'Amount associated with this specific transaction log entry, in smallest currency unit.';

-- Trigger for updated_at on payment_intents (assuming function exists)
-- CREATE TRIGGER set_timestamp_payment_intents
-- BEFORE UPDATE ON payment_intents
-- FOR EACH ROW
-- EXECUTE FUNCTION trigger_set_timestamp(); 