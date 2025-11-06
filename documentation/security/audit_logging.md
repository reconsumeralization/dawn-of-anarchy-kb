# Audit Logging System

This document describes the design and implementation of the application's audit logging system.

## Goals

*   Record significant actions performed by users and the system.
*   Provide a detailed, immutable trail for security analysis, troubleshooting, and compliance purposes.
*   Ensure logs are tenant-aware where applicable.
*   Facilitate querying and analysis of audit data.

## Core Components

1.  **Logged Events (`@src/audit/events.py`)**
    *   A comprehensive list of auditable actions is defined in the `AuditEventType` Enum.
    *   Events cover categories such as: Authentication, API Key Management, Resource CRUD (Products, Users, etc.), Authorization/Permissions, Tenant Management, Configuration Changes, Data Operations, Webhooks, and Security Events.
    *   Naming convention: `DOMAIN.ENTITY.ACTION[.STATUS]` (e.g., `user.login.success`, `product.update`).

2.  **Log Structure (`@src/models/audit_log.py`)**
    *   The `AuditLogEntry` Pydantic model defines the standard structure:
        *   `id`: Unique log entry ID (UUID).
        *   `timestamp`: Event time in UTC.
        *   `event_type`: Type of event (from `AuditEventType`).
        *   `status`: Outcome (`success`, `failure`, `pending`).
        *   `tenant_id`: Associated tenant ID (nullable).
        *   `user_id`: Associated user ID (nullable).
        *   `actor_info`: Identifier of the actor (user email, system process, API key prefix).
        *   `source_ip`: Source IP address (`inet` type).
        *   `trace_id`: Request correlation ID (nullable string).
        *   `target_resource_type`: Type of resource affected (e.g., 'Product', nullable string).
        *   `target_resource_id`: ID of the resource affected (nullable string).
        *   `old_value`: JSON(B) snapshot of data before change (optional).
        *   `new_value`: JSON(B) snapshot of data after change (optional).
        *   `details`: Additional textual context (nullable text).
        *   `failure_reason`: Reason for failure if status is `failure` (nullable text).

3.  **Storage (`@database/schemas/audit_schema.sql`)**
    *   **Mechanism:** Dedicated PostgreSQL database table named `audit_logs`.
    *   **Schema:** Matches the `AuditLogEntry` model. `old_value` and `new_value` use `JSONB` for efficient storage and potential querying.
    *   **Indexing:** Indexes are created on `timestamp`, `event_type`, `tenant_id`, `user_id`, `actor_info`, `target_resource_type`/`id`, and `trace_id` to support common query patterns.
    *   **Retention Policy:** (To Be Defined based on compliance requirements). Example: Retain active logs in the primary table for 90 days, archive older logs (e.g., to S3/data warehouse) for 1-7 years, then securely delete.

4.  **Implementation (`@src/lib/audit_logger.py`)**
    *   **Core Function:** `log_audit_event(...)` centralizes log creation.
        *   Accepts event details (type, status, target, changes, etc.).
        *   Optionally accepts a FastAPI `Request` object to automatically extract context (IP, user, tenant, trace ID) from request headers and state.
        *   Allows overriding context fields for logging from background tasks.
        *   Validates data using `AuditLogEntryCreate`.
        *   Calls a dedicated `audit_service` (currently mocked) to persist the log entry (ideally asynchronously via background tasks or a queue).
    *   **Strategy:** A combination approach is recommended:
        *   **Explicit Calls:** Use `await log_audit_event(...)` within business logic for critical actions (CRUD, auth changes, permission updates) where detailed context (like specific failure reasons or precise old/new values) is essential.
        *   **Decorators:** Consider creating decorators for simpler, repetitive actions where context needs are minimal.
        *   **Middleware:** Potentially use middleware for very high-level request logging if needed, but generally less useful for detailed auditing.

5.  **Security & Immutability**
    *   **Database Permissions:** The application user connecting to the database should ideally have only `INSERT` permissions on the `audit_logs` table. Direct `UPDATE` or `DELETE` should be prohibited at the DB level for application roles.
    *   **Access Control:** Access to query audit logs (via API or direct DB access) must be strictly controlled and limited to authorized personnel (e.g., Security, Compliance, Admin roles).
    *   **Append-Only Concept:** While true append-only might require specialized databases, the principle is enforced through restricted permissions.
    *   **Log Exporting (Optional):** For higher assurance or long-term retention, consider periodically exporting logs to a separate, potentially WORM (Write-Once, Read-Many) storage system (e.g., S3 with object locking, dedicated log management service).
    *   **Monitoring:** Monitor for any attempts to tamper with log storage or access controls.

## Accessing Audit Logs

*   (To Be Defined) An internal API endpoint or interface should be created for authorized users to query and view audit logs based on filters (time range, user, tenant, event type, resource ID, etc.).
*   Direct database access should be restricted.

## Log Review Process

*   (To Be Defined) Establish regular procedures for reviewing audit logs, especially for critical security events (login failures, permission changes, tenant deletions, etc.). 