# Payment Gateway Integration

This document details the design of the payment gateway integration layer.

## Goals

*   Provide a consistent interface for interacting with different payment providers.
*   Support tenant-specific configurations (API keys, webhook secrets).
*   Ensure robustness and clear error handling.
*   Facilitate logging and auditing of payment operations.

## Core Components

1.  **Base Abstraction (`@src/integrations/payment/base.py`)**
    *   Defines the `PaymentGatewayBase` abstract class with methods:
        *   `get_config(tenant_id)`: Fetches tenant-specific gateway config.
        *   `create_payment_intent(...)`: Initiates a payment.
        *   `capture_payment(...)`: Captures an authorized payment (if needed).
        *   `refund_payment(...)`: Processes refunds.
        *   `handle_webhook(...)`: Verifies and parses incoming webhooks.
    *   Defines custom exceptions: `GatewayConfigError`, `PaymentProcessingError`, `WebhookProcessingError`.

2.  **Concrete Implementations (e.g., `@src/integrations/payment/stripe.py`)**
    *   Classes like `StripeGateway` inherit from `PaymentGatewayBase`.
    *   Implement the abstract methods using the specific provider's API/SDK.
    *   Use the `get_config` method internally to fetch appropriate credentials for the given `tenant_id` before making API calls.

3.  **Configuration Management**
    *   **Tenant-Specific Keys:**
        *   **Storage:** Recommended approach is to store sensitive keys (API secret keys, webhook signing secrets) securely, encrypted at rest, in a dedicated `tenant_configurations` database table or equivalent secure store, associated with `tenant_id` and `gateway_name` (e.g., 'stripe').
        *   **Retrieval:** The `get_tenant_payment_config(tenant_id, gateway_name)` function (currently mocked in `stripe.py`) is responsible for fetching and decrypting these keys.
    *   **Default/Fallback Keys:**
        *   Configured in `@config/settings.py` under `ExternalAPISettings` (e.g., `stripe_default_secret_key`, `stripe_default_webhook_secret`).
        *   Used by gateway implementations (`get_config`) if no tenant-specific keys are found.
    *   **Public Keys:** Default public keys (e.g., `stripe_default_public_key`) can be stored directly in settings.

4.  **Models (`@src/models/payment.py`)**
    *   `PaymentIntentStatus` (Enum): Standardized internal status representation.
    *   `PaymentTransactionType` (Enum): Standardized event types.
    *   `PaymentIntent` (Base/Create/Update/Read): Pydantic models for storing intent details in the database, linked to `tenant_id`.
    *   `TransactionLog` (Base/Create/Read): Pydantic models for logging individual gateway events/transactions, linked to `tenant_id`.

5.  **Database Schema (`@database/schemas/payment_schema.sql`)**
    *   `payment_intents` table: Stores the state of payment intents initiated through the system.
    *   `payment_transactions` table: Provides an audit log of all interactions and webhook events related to payments.
    *   Both tables include `tenant_id` for data isolation and relevant indexes.

6.  **API Endpoints (`@src/endpoints/payments.py`)**
    *   `POST /intents`: Initiates a payment intent via the selected gateway.
        *   Resolves `tenant_id` from the authenticated user.
        *   Uses a dependency (`get_payment_gateway`) to get the correct gateway instance.
        *   Calls the gateway's `create_payment_intent`.
        *   Uses background tasks to store intent data in the database.
        *   Returns necessary info (e.g., client secret) to the frontend.
    *   `POST /webhooks/{gateway_name}`:
        *   Handles incoming webhook events.
        *   Uses the `gateway_name` to select the correct handler.
        *   **Requires robust `tenant_id` resolution** (e.g., via tenant-specific endpoint URLs or metadata lookup) to retrieve the correct webhook secret for signature verification via `gateway.handle_webhook`.
        *   Uses background tasks to log the event (`payment_transactions`) and update the corresponding `payment_intents` record.
        *   Responds quickly with 2xx/4xx to the gateway.

## Error Handling Strategies

*   **Gateway API Errors (`PaymentProcessingError`):**
    *   Caught during API calls (create intent, refund, etc.).
    *   Logged with details.
    *   Return appropriate HTTP errors to the client (e.g., 400 Bad Request, 503 Service Unavailable).
    *   Store relevant error details in `payment_intents.last_payment_error`.
*   **Configuration Errors (`GatewayConfigError`):**
    *   Raised if tenant-specific keys or necessary defaults are missing.
    *   Logged.
    *   Return HTTP 503 Service Unavailable, indicating a configuration issue prevents processing.
*   **Webhook Errors (`WebhookProcessingError`):**
    *   Raised for signature verification failures or invalid payloads.
    *   Logged.
    *   Return HTTP 400 Bad Request to the gateway (as per most gateway recommendations) to prevent retries for fundamentally bad requests.
*   **Database/Internal Errors:**
    *   Standard application error handling (log, return 500 Internal Server Error).
*   **Gateway Downtime:**
    *   API calls might timeout or return specific errors. Implement retries with exponential backoff for transient issues where appropriate (e.g., using libraries like `tenacity`).
    *   Monitor gateway status pages.

## Tenant Resolution for Webhooks (Key Challenge)

Securely determining the `tenant_id` for an incoming webhook is crucial for signature verification. Options:

1.  **Tenant-Specific Endpoints:** Each tenant configures `https://<app_domain>/webhooks/{gateway_name}/{tenant_id}` in their gateway settings. (Most secure, requires infra/routing support).
2.  **Metadata Injection:** Include `tenant_id` in the metadata when creating payment intents/subscriptions. Parse the webhook payload *before* verification to extract `tenant_id`. (Less secure, relies on gateway sending metadata reliably in all relevant event types).
3.  **Lookup via Gateway ID:** If the webhook contains a unique ID (like `gateway_intent_id`), look up the corresponding `payment_intents` record in the DB to find the `tenant_id`. (Adds DB lookup latency before verification).

**Recommendation:** Prioritize tenant-specific endpoints if feasible. If not, carefully evaluate the security and reliability of metadata injection for the specific gateway(s). 