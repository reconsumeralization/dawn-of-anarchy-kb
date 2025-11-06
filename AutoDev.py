import asyncio
from playwright.async_api import async_playwright, Playwright
import argparse
import requests
import logging
import time
from datetime import datetime
import os # Added for screenshot directory creation

# --- Configuration ---
CDP_VERSION_URL = "http://127.0.0.1:9222/json/version"
SCREENSHOT_DIR = "playwright_screenshots" # Directory to save error screenshots

# --- Selectors (XPath provided by user - VERIFY THESE MANUALLY) ---
# !! IMPORTANT: These XPaths are likely specific to a certain Cursor version/state and WILL break. !!
# !! Find more robust selectors if possible (IDs, data-testid, roles) or be prepared to update these frequently. !!
CHAT_INPUT_XPATH = "/html/body/div[2]/div[1]/div/div/div[2]/div[1]/div[3]/div/div/div[2]/div[1]/div[4]/div/div[2]/div[3]/div/div/div[2]/div[1]/div/div/div[2]/div/div/div[2]/div[2]/div[2]/div[1]/div/div[1]/div/div/div/div[1]/p"
SEND_BUTTON_XPATH = "/html/body/div[2]/div[1]/div/div/div[2]/div[1]/div[3]/div/div/div[2]/div[1]/div[4]/div/div[2]/div[3]/div/div/div[2]/div[1]/div/div/div[2]/div/div/div[2]/div[2]/div[2]/div[2]/div/div/div/div[2]/div[2]/span"

# Logging setup
logging.basicConfig(
    filename="autodev_bulk_prompts.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
# Ensure screenshot directory exists
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

# --- Complete PROMPTS List for Comprehensive System Development ---
PROMPTS = [
    # --- 0. Foundational Setup & Architecture ---
    """
    **(Setup - Lead System Architect)** As the **Lead System Architect**, at your prime and experienced in designing scalable cloud-native applications, your first task is to define the **high-level system architecture**.
    1.  **Diagram:** Create a MermaidJS diagram (`@documentation/architecture/system_overview.md`) showing the main components (API Gateway, Core Services (FastAPI App), Database (PostgreSQL), Cache (Redis), Background Job Queue (Celery), Message Queue (e.g., RabbitMQ/Kafka - distinct from Celery backend if needed), Potential Frontend, External APIs, Observability Stack).
    2.  **Core Tech Stack:** Justify the choice of FastAPI, PostgreSQL, Redis, Celery, and any Message Queue in `@documentation/architecture/technology_stack.md`. Briefly mention alternatives considered and why these were chosen (performance, ecosystem, team familiarity assumed).
    3.  **Directory Structure:** Reiterate and confirm the core project structure (`@src`, `@tests`, `@documentation`, `@config`, `@scripts`, `@data`, `@database`, `@monitoring`, `@ci`, `@templates`, `@locales`, `@infrastructure`, `@tools`). Briefly outline the purpose of each *top-level* directory in `@documentation/project_structure.md`.
    4.  **API Design Philosophy:** Define the core principles for API design (e.g., RESTful principles, JSON:API adherence or simpler REST, statelessness, versioning strategy placeholder) in `@documentation/api/design_philosophy.md`.
    5.  **(UNIQUE) Multi-Tenancy Strategy:** Define the chosen multi-tenancy approach (e.g., Shared Database/Shared Schema with Discriminator, Shared Database/Separate Schema, Separate Databases) and justify the choice. Outline implications for DB schema, API design, and data isolation in `@documentation/architecture/multi_tenancy.md`. Create placeholder tenant identification logic in `@src/middleware/tenant_resolver.py`.
    """,
    """
    **(Setup - Expert Data Modeler / DBA)** Acting as the **Expert Data Modeler and Database Administrator**, your role is crucial for data integrity, performance, and scalability.
    1.  **Schema Strategy:** Define the overall database schema strategy in `@database/README.md`. Include naming conventions, primary key strategy (UUID recommended for distributed systems), FK strategy, indexing philosophy (when to add indexes), and migration approach (confirm Alembic setup - `@database/alembic.ini`, `@database/alembic_env.py`).
    2.  **Core Entities & Conceptual ERD:** Define initial core entities (User, Organization/Tenant, Product, Order, Customer, Address, etc.) and their high-level relationships. Sketch a conceptual ERD using MermaidJS in `@documentation/database/conceptual_erd.md`. Include considerations for the chosen multi-tenancy strategy.
    3.  **(UNIQUE) Data Archiving & Lifecycle:** Outline the strategy for managing data lifecycle (e.g., soft deletes, moving old records to archive tables/databases, GDPR compliance). Define initial policies in `@documentation/database/data_lifecycle.md`. Create placeholder schema elements for soft deletes (e.g., `deleted_at` timestamp, `is_deleted` boolean).
    """,
    """
    **(Setup - API Architect — Deepened)**  
    As the **API Design and Governance Specialist**, your responsibility is to ensure consistency, usability, security, and operational transparency across all APIs.

    1.  **Error Handling (Robust):**  
        - In `@documentation/api/error_handling.md`, define:  
            - A standard JSON error response format (`code`, `message`, `details`, `trace_id`, `timestamp`)  
            - Mapping of all common error types (Validation, AuthN, AuthZ, Server, NotFound, RateLimit, TenantNotFound, Conflict, UnprocessableEntity) to HTTP Status Codes and the defined format  
            - Guidelines for error logging, traceability, and user-facing vs. internal error separation  
            - Create placeholder exception classes in `@src/exceptions/api_exceptions.py` with docstrings and example usage

    2.  **Configuration Management (Holistic):**  
        - Define the structure for application configuration in `@config/settings.py` using Pydantic `BaseSettings`, covering:  
            - Database (URL, pool size, read replicas)  
            - Auth secrets (JWT, OAuth2, API keys)  
            - Cache (Redis, TTLs, failover)  
            - Celery Broker/Backend (URLs, task routing)  
            - Message Queue (host, credentials, topic/queue names)  
            - Logging (level, format, external sinks)  
            - External API keys (naming, rotation policy)  
            - Tenant Resolver config (header, subdomain, token claim)  
            - Environment management (dev, staging, prod via `.env` files)  
        - Create a sample `.env.example` file with comments for each variable

    3.  **Asynchronous API Patterns (Comprehensive):**  
        - In `@documentation/api/async_patterns.md`, define and compare:  
            - Callback URLs (Webhooks) with security and retry strategies  
            - Polling with `Location` header and status endpoint, including sample code  
            - Server-Sent Events (SSE) and WebSockets for real-time updates  
            - When to use each pattern, with pros/cons and example use cases  
            - Document the preferred approach(es) for the platform, with code snippets and error handling notes
    """,
    """
    **(Design - Security Architect | Enhancement Mode)**  
    As a **Security Architect specializing in Authentication & Authorization for multi-tenant SaaS platforms**, your mission is to architect a security system that is robust, extensible, and future-proof.  
    **Inputs:**  
    - Leverage concepts from `@dawn-of-anarchy-knowledge-base-py/data/concept_authentication.json`, `@data/core_concepts/advanced_auth_permissions.json`, and cross-reference with `@data/core_concepts/response_templates_and_localization.json` for error/localization best practices.  
    **Tasks:**  
    1.  **Database Schema (Comprehensive):**  
        - Define secure SQL DDL for all auth-related entities in `@database/schemas/auth_schema.sql`:  
            - `users` (Argon2-hashed password, tenant/org linkage, status, MFA fields, audit columns)  
            - `roles` (tenant-specific, hierarchical support, description)  
            - `permissions` (granular, resource:action:scope, localizable descriptions)  
            - `user_roles` (multi-role support, effective date, audit)  
            - `api_keys` (hashed, user/tenant linkage, scopes, expiration, status, last_used_at)  
            - `oauth_clients` (PKCE, redirect URIs, tenant linkage, secret rotation)  
            - `sessions` (server-side, JWT fallback, device info, IP, expiry, audit)  
        - Ensure all FKs and constraints enforce tenant boundaries and soft delete support.
    2.  **Data Models (Pydantic, Extensible):**  
        - Define Pydantic models in `@src/auth/models.py` and `@src/permissions/models.py` with full type annotations, validation, and OpenAPI docstrings.  
        - Include tenant IDs, status fields, and extension points for custom claims/fields.
    3.  **Auth Flows (Deep Dive):**  
        - Document OAuth2 Authorization Code and Client Credentials flows, including PKCE, refresh tokens, and error handling.  
        - Describe API Key mechanism (tenant scope, rotation, revocation, audit logging).  
        - Include sequence diagrams and edge-case handling (e.g., compromised key, tenant deactivation).
    4.  **RBAC (Advanced):**  
        - Define a flexible RBAC structure:  
            - Permissions as `resource:action:scope` (e.g., `product:read:tenant`, `order:update:own`)  
            - Tenant-scoped roles, inheritance, and custom role creation  
            - Provide real-world examples and migration strategy for evolving permissions.
    5.  **Session Management (Best Practices):**  
        - Specify JWT (with claims: user_id, tenant_id, roles, perms, exp, iat, jti, device) and server-side (Redis, session_id, user/tenant info, device/IP, expiry, revocation) strategies.  
        - Reference `@src/sessions/session_manager.py` and outline session timeout, renewal, and invalidation logic.  
        - Address session fixation, concurrent session limits, and audit trails.
    6.  **Documentation Outline (Comprehensive):**  
        - Outline `@documentation/api/auth.md` with sections for:  
            - Overview, Database Schema, Data Models, Auth Flows, RBAC, Session Management, Security Best Practices, Error Codes, Localization, Cross-References.
    7.  **API Examples (Rich):**  
        - Create detailed request/response examples for all core auth flows in `@documentation/data/auth_examples.json`, including:  
            - OAuth2 (all grant types), API Key usage, RBAC enforcement, session creation/validation, error cases (localized), and multi-tenant edge cases.
    8.  **Cross-References:**  
        - Link to all related modules, documentation, and error/response template systems for holistic understanding.
    """,
    """
    **(Splitter - Backend Lead | Enhancement Mode)**  
    As the **Backend Engineering Lead**, decompose the 'Advanced Auth & Permissions System' into modular, testable components. For each, define:  
    - Primary classes/functions  
    - Responsibilities  
    - Interactions  
    - Extension points  
    - Cross-file dependencies  
    **Components:**  
    *   `@src/auth/oauth_handler.py`: Full OAuth2 logic (all grant types, PKCE, error handling, tenant-aware client validation, refresh token rotation, audit logging).  
    *   `@src/auth/api_key_handler.py`: API key logic (tenant/scope validation, key rotation, revocation, audit, rate limiting, ref `@src/auth/models.py`).  
    *   `@src/auth/password_hasher.py`: Password hashing/verification (Argon2, pepper, upgrade path, timing attack resistance).  
    *   `@src/permissions/roles.py`: Role/permission management (tenant context, inheritance, dynamic role creation, ref `@src/permissions/models.py`).  
    *   `@src/permissions/checker.py`: Permission checking logic (user principal with tenant info, context-aware checks, batch permission evaluation).  
    *   `@src/sessions/session_manager.py`: Session core logic (creation, validation, renewal, invalidation, device/IP tracking, audit).  
    *   `@src/middleware/tenant_resolver.py`: Tenant identification (subdomain, header, token claim, fallback, error handling, logging).  
    *   `@src/middleware/auth_middleware.py`: Request interception, credential verification, principal loading (tenant info, device, MFA), depends on tenant resolver, supports pluggable auth backends.  
    *   `@src/middleware/permission_middleware.py`: Middleware/decorator for permission checks (tenant context, error localization, audit, supports async and sync endpoints).
    """,
    """
    **(TDD - QA Engineer | Enhancement Mode)**  
    As a meticulous **QA Engineer specializing in backend testing**, write comprehensive `pytest` unit tests in `@tests/unit/test_api_key_validation.py` for `@src/auth/api_key_handler.py`.  
    **Requirements:**  
    - Mock DB and time  
    - Cover:  
        - Valid key (correct tenant/scope, not expired, active user)  
        - Invalid key (wrong value, revoked, expired, wrong tenant, insufficient scope, inactive user)  
        - Malformed key (format errors, length, encoding)  
        - Hashed key comparison (timing attack resistance)  
        - Key rotation and audit logging  
        - Rate limiting and abuse scenarios  
        - Localization of error messages  
    - Parameterize tests for edge cases and multi-tenant scenarios.
    """,
    """
    **(TDD - QA Engineer | Enhancement Mode)**  
    Continue your role: Write exhaustive `pytest` unit tests in `@tests/unit/test_session_management.py` for `@src/sessions/session_manager.py`.  
    **Requirements:**  
    - Mock storage (Redis or in-memory), time, and device/IP  
    - Cover:  
        - Session creation (with/without device info, multi-tenant)  
        - Validation (active, expired, revoked, wrong tenant)  
        - Data storage (tenant_id, user_id, device, IP, roles)  
        - Retrieval (by session_id, by user/tenant)  
        - Expiration (absolute, idle timeout, forced logout)  
        - Invalidation (single, all for user, all for tenant)  
        - Handling invalid IDs (malformed, not found)  
        - Audit logging and concurrent session limits  
        - Localization of error responses  
    - Parameterize for edge cases and concurrency.
    """,
    """
    **(Implementation - Security Engineer | Enhancement Mode)**  
    Implement robust password hashing logic in `@src/auth/password_hasher.py` using `passlib` with Argon2 defaults, pepper support, and upgrade path for future algorithms.  
    - Include functions for hash, verify, needs_upgrade, and timing-safe comparison.  
    - Add docstrings, type hints, and test coverage.
    """,
    """
    **(Implementation - Backend Developer | Enhancement Mode)**  
    Implement the core API key validation logic in `@src/auth/api_key_handler.py` based on the enhanced design and TDD tests.  
    - Include placeholder DB lookups with tenant context, scope checks, key rotation, revocation, and audit logging.  
    - Ensure timing-safe comparison and error localization.  
    - Add docstrings, type hints, and test coverage.
    """,

    # --- Product CRUD & Docs ---
    """
    **(Design - Backend Developer)** As a **Core Backend Developer**, design the Product entity, considering multi-tenancy.
    1.  **Database Schema:** Define SQL DDL for `products` table (`id`, `tenant_id` (FK), `name`, `description`, `sku` (unique per tenant?), `price`, `stock`, `category_id` (FK), `created_at`, `updated_at`, `is_active`) in `@database/schemas/product_schema.sql`. Define `categories` table (`id`, `tenant_id`, `name`).
    2.  **Data Models:** Define Pydantic models (`ProductCreate`, `ProductUpdate`, `ProductRead`) in `@src/models/product.py`. Include validation and `tenant_id` awareness where needed (e.g., read model might not expose it).
    """,
    """
    **(Docs - Technical Writer)** As the **Lead Technical Writer**, create comprehensive documentation for Product Management in `@documentation/kb/product_management.md`. **Inputs:** Placeholders `@src/endpoints/products.py`, `@src/models/product.py`, GraphQL/REST examples. **Content:** Intro, Detailed REST endpoints (CRUD, considering tenant context implicitly), Detailed GraphQL equivalents, Request/Response examples, Model refs, Links to versioning/changelog (`@documentation/api/versioning.md`, `@documentation/changelogs/product_api.md`). Ensure clarity for external developers using specific tenant contexts.
    """,
    """
    **(Splitter - Backend Lead)** Coordinate the Product feature implementation. Outline sections for `@documentation/kb/product_management.md`. Detail expected structure for REST/GraphQL operations, referencing files/examples. Define implementation tasks for `@src/endpoints/products.py` CRUD handlers, ensuring tenant isolation (e.g., queries always filter by tenant ID from authenticated principal).
    """,
    """
    **(TDD - QA Engineer)** Write `pytest` API tests in `@tests/api/test_products.py` for 'Create Product' (`POST /products`). **Role:** Ensure API contract adherence and tenant isolation. **Requirements:** `TestClient`. Mock auth/perms (providing tenant context) & DB. Test: Success (201), Validation (400), Auth (401/403), Conflicts (409 - SKU within tenant). Verify response. Ensure one tenant cannot create products for another.
    """,
    """
    **(TDD - QA Engineer)** Extend `@tests/api/test_products.py` for 'Update Product' (`PUT/PATCH /products/{id}`). **Role:** Verify update logic and security. **Requirements:** Test `PUT` & `PATCH`. Mock auth/perms (with tenant) & DB. Test: Success (200), Not Found (404), Validation (400), Auth (401/403). Crucially, test that a user from Tenant A *cannot* update a product belonging to Tenant B (expect 404 or 403).
    """,

    # --- Product Listing Optimization ---
    """
    **(Design - Performance Engineer)** As a **Performance Engineer** focused on API optimization, design the optimized product listing endpoint (`GET /products`), ensuring tenant isolation and performance. **Goal:** Efficient, secure data retrieval. **Tasks:**
    1.  **API Parameters:** Define parameters for pagination, filtering (category, price, search, status), sorting. Ensure filters are compatible with tenant isolation.
    2.  **Response Structure:** Define response including product list and pagination metadata.
    3.  **Query Parsing:** Outline safe parsing/validation logic in `@src/lib/query_parsers.py`.
    4.  **Caching Strategy:** Define tenant-aware caching (cache key includes tenant_id). Ref `@src/lib/caching/product_cache.py`, `@config/cache.py`. Invalidation must consider tenant context.
    5.  **Indexing:** Recommend indexes on `products` table (including `tenant_id`, filterable/sortable columns) in `@database/schemas/product_schema.sql`.
    6.  **Documentation:** Outline docs in `@documentation/api/products.md#listing` and `@documentation/features/caching.md`.
    """,
    """
    **(Config - DevOps Engineer)** As the **DevOps Engineer**, define cache configuration in `@config/cache.py` using Pydantic `BaseSettings`. Include `CACHE_TYPE`, `CACHE_DEFAULT_TIMEOUT`, `CACHE_REDIS_URL`. Ensure integration with main settings.
    """,
    """
    **(TDD - QA Engineer)** Write `pytest` API tests in `@tests/api/test_products_list.py` for 'Product Listing Endpoint'. **Role:** Verify query parameters and tenant isolation. **Requirements:** Mock DB & auth (simulate requests from different tenants). Test: Default list (correct tenant), Pagination, Filtering, Sorting. Test that Tenant A's request only returns Tenant A's products. Test invalid parameters (400).
    """,
    """
    **(TDD - QA Engineer)** Write `pytest` unit tests in `@tests/unit/test_product_cache.py` for `@src/lib/caching/product_cache.py`. **Role:** Ensure tenant-aware cache logic. **Requirements:** Mock cache backend & data fetching. Test: Cache hit (correct tenant), Cache miss (fetch & store), Correct tenant-aware key generation, Cache invalidation (for specific tenant).
    """,

    # --- Payment Gateways ---
    """
    **(Design - Integration Specialist)** As an **Integration Specialist** (Payments), design the payment gateway integration layer, considering potential tenant-specific configurations. **Goal:** Abstract complexity, ensure robustness. **Inputs:** `@data/core_concepts/payment_gateway_integration.json`. **Tasks:**
    1.  **Abstract Base Class:** Define `PaymentGatewayBase` in `@src/integrations/payment/base.py` with core methods (`create_payment_intent`, `capture_payment`, `refund_payment`, `handle_webhook`, `get_config(tenant_id)`, `get_payment_methods`, `delete_payment_method`) and standard exceptions.
    2.  **Concrete Implementation:** Outline Stripe (`@src/integrations/payment/stripe.py`), inheriting Base. Include tenant-specific API key management, webhook signature verification, and robust error handling.
    3.  **Configuration:** Implement secure storage for tenant-specific gateway keys (encrypted in tenant settings table or vault service). Add default/fallback keys in `@config/settings.py`.
    4.  **API Endpoints:** Define endpoints in `@src/endpoints/payments.py` for payment operations with proper tenant resolution and authentication.
    5.  **Models & Schema:** Design `PaymentIntent`, `TransactionLog` models with tenant isolation and comprehensive audit fields.
    6.  **Error Handling:** Create specific exception classes for gateway errors, with standardized error response formats.
    7.  **Documentation:** Create detailed documentation including sequence diagrams for payment flows and webhooks.
    """,
    """
    **(Splitter - Backend Lead)** Deconstruct 'Payment Gateway Integration':
    1.  `@src/integrations/payment/base.py`: Implement abstract methods with comprehensive typing, docstrings, and tenant awareness.
    2.  `@src/integrations/payment/stripe.py`: Develop full Stripe implementation with SDK integration, error mapping, and tenant-specific config management.
    3.  `@src/endpoints/payments.py`: Build RESTful endpoints with proper validation, authentication middleware, and tenant context propagation.
    4.  `@config/settings.py`: Create PaymentGatewaySettings class with all required configuration options and environment variables.
    5.  `@src/models/payment.py`: Design comprehensive data models with validation rules, status tracking, and tenant isolation.
    6.  `@database/schemas/payment_schema.sql`: Create optimized schema with appropriate indexes, constraints, and audit fields.
    7.  `@documentation/integrations/payments.md`: Document complete API reference, integration guides, and security considerations.
    """,

    # --- Webhook System ---
    """
    **(Design - System Architect)** Design a robust, tenant-aware webhook system. **Goal:** Create a decoupled, resilient event notification system with tenant isolation. **Inputs:** Review existing event-driven patterns. **Tasks:**
    1.  **Event Types:** Define comprehensive domain-based event types in `@src/events/types.py` with clear naming conventions and categorization by domain.
    2.  **Subscription Model:** Create database schema and Pydantic models for webhook subscriptions with tenant isolation, event filtering, validation, and rate limiting capabilities.
    3.  **Payload Structure:** Design a standardized payload schema with event metadata, tenant context, timestamps, and resource identifiers.
    4.  **Delivery & Retry:** Implement a reliable delivery system with exponential backoff, circuit breakers, and persistent delivery tracking.
    5.  **Security:** Design HMAC-SHA256 payload signing with key rotation support and IP filtering capabilities.
    6.  **API Endpoints:** Create tenant-scoped CRUD endpoints with robust validation and authentication.
    7.  **Internal Components:** Build an event emission system that efficiently routes events to appropriate tenant subscriptions.
    8.  **Documentation:** Create comprehensive documentation covering all aspects from setup to troubleshooting.
    """,
    """
    **(Splitter - Backend Lead)** Break down 'Webhook System' implementation:
    1.  **Events & Payloads:** Implement a structured event type system with domain categorization, validation helpers, and standardized payload format with required security fields.
    2.  **Subscription Management:** Build database models, validation logic, and API endpoints for managing webhook subscriptions with tenant isolation.
    3.  **Emission System:** Develop efficient event filtering, tenant-specific subscription lookup, and queue management with proper error handling.
    4.  **Delivery Infrastructure:** Implement asynchronous delivery workers, retry management with configurable policies, and comprehensive delivery status tracking.
    5.  **Security Layer:** Create robust payload signing, verification, and IP validation with proper secret management.
    6.  **Monitoring & Debugging:** Add tools for webhook testing, delivery inspection, and performance monitoring with tenant context.
    7.  **Documentation:** Develop clear documentation covering subscription management, security considerations, and troubleshooting guides.
    """,
    """
    **(TDD - QA Engineer)** Write comprehensive `pytest` tests for webhook retry logic in `@tests/unit/test_webhook_retry.py`. Test exponential backoff implementation, jitter factor, maximum retries, dead-letter handling, and tenant-specific retry policies. Mock time and delivery service to validate retry intervals and lifecycle state transitions. Include failure scenarios, recovery paths, and edge cases with various HTTP error codes.
    """,

    # --- Internationalization & Localization (i18n/l10n) ---
    """
    **(Design - Frontend/API Architect)** As an Architect focused on **Global User Experience**, design the internationalization (i18n) and localization (l10n) strategy. **Goal:** Support multiple languages and regional formats throughout the application. **Tasks:**
    1.  **Locale Resolution:** Define how user locale is determined (e.g., `Accept-Language` header, user profile setting, URL prefix). Implement middleware (`@src/middleware/locale_resolver.py`) to set locale context.
    2.  **Translation Management:** Choose a translation file format (e.g., `.po`, `.json`, `.yaml`) and library (e.g., `babel`, `python-i18n`). Structure translation files in `@src/locales/` (e.g., `@src/locales/en/LC_MESSAGES/messages.po`). Define workflow for adding/updating translations.
    3.  **API Response Localization:** Plan how API responses (error messages, descriptive text) will be translated based on resolved locale. Integrate translation calls into exception handling and response formatting (`@src/lib/localization.py`).
    4.  **Data Localization:** Identify data fields needing localization (e.g., product descriptions, category names). Design strategy: Store multiple translations in DB (e.g., `product_translations` table) OR rely solely on translation keys stored in main table. Document in `@documentation/features/localization.md`.
    5.  **Formatting:** Plan handling of dates, times, numbers, currencies based on locale using appropriate libraries. Integrate into presentation layers / API responses where needed.
    """,
    """
    **(Implementation - Backend Developer)** Implement the locale resolver middleware (`@src/middleware/locale_resolver.py`) to parse `Accept-Language` header and set a locale on the request state. Implement basic translation function placeholder in `@src/lib/localization.py` using chosen library.
    """,

    # --- Audit Logging ---
    """
    **(Design - Security/Compliance Engineer)** As the **Security and Compliance Engineer**, design a comprehensive Audit Logging system. **Goal:** Create an immutable, detailed record of significant actions for security analysis and compliance. **Tasks:**
    1.  **Logged Events:** Define critical events to audit (e.g., Login success/failure, Logout, Password change, API key create/delete, Resource create/update/delete (Products, Orders, Users), Permission changes, Tenant setting changes, Exports initiated). Create Enum/constants in `@src/audit/events.py`.
    2.  **Log Content:** Define the standard audit log entry structure (Timestamp, Event Type, User ID, Tenant ID, Source IP, Target Resource ID/Type, Old Value (optional), New Value (optional), Status (Success/Failure), Trace ID). Define Pydantic model in `@src/models/audit_log.py`.
    3.  **Storage:** Choose storage mechanism (e.g., Dedicated DB table `audit_logs`, separate logging service like ELK/Splunk, append-only log file). Define schema if using DB (`@database/schemas/audit_schema.sql`). Ensure appropriate indexing for querying. Consider retention policy.
    4.  **Implementation Strategy:** Plan how audit logs are generated (e.g., Decorators on service methods, Middleware intercepting requests, Explicit calls within business logic). Outline core logging function in `@src/lib/audit_logger.py`.
    5.  **Security & Immutability:** Discuss measures to protect audit logs from tampering (e.g., restricted DB permissions, write-only access, exporting to WORM storage).
    6.  **Documentation:** Document the audit logging system, logged events, log format, and access procedures in `@documentation/security/audit_logging.md`.
    """,
    """
    **(Implementation - Backend Developer)** Implement the core audit logging function `log_audit_event(...)` in `@src/lib/audit_logger.py`. Implement a decorator (`@audit_log_action(event_type=...)`) that can be applied to service methods to automatically log calls. Implement the DB model (`@src/models/audit_log.py`) and schema (`@database/schemas/audit_schema.sql`).
    """,

    # --- Observability & Monitoring (DevOps / SRE) ---
    """
    **(Design - DevOps/SRE)** As the **Site Reliability Engineer (SRE)**, design the observability stack. **Goal:** Ensure visibility into application health and performance. **Tasks:**
    1.  **Metrics:** Plan integration of Prometheus client (`@src/lib/monitoring/metrics.py`) exposing standard metrics (requests, latency, errors via middleware) and business metrics. Define middleware `@src/middleware/metrics_middleware.py`. Ensure metrics are tenant-aware where applicable.
    2.  **Tracing:** Plan OpenTelemetry integration (`@src/lib/monitoring/tracing.py`). Configure auto-instrumentation. Define middleware `@src/middleware/tracing_middleware.py`. Ensure trace context propagates through Celery jobs and external calls.
    3.  **Logging:** Define structured logging format (JSON) in `@config/logging.py`. Plan log aggregation strategy. Ensure request/trace/tenant IDs are included.
    4.  **Health Checks:** Define health check endpoint (`@src/endpoints/health.py`) checking dependencies. Include deep checks (e.g., can write/read from DB/Cache).
    5.  **Dashboards:** Outline key Grafana dashboards in `@monitoring/dashboards/` (overview, tenants, performance, errors).
    6.  **Alerting:** Define critical alerting rules in `@monitoring/alerts/critical_alerts.yaml`.
    7.  **Documentation:** Create `@documentation/ops/observability.md`.
    """,
    """
    **(Implementation - DevOps/SRE)** Implement basic health check endpoint `@src/endpoints/health.py`. Setup structured logging `@config/logging.py` and basic request logging middleware `@src/middleware/logging_middleware.py`.
    """,

    # --- CI/CD & Deployment (DevOps Engineer) ---
    """
    **(Design - DevOps Engineer)** Design the CI/CD pipeline and deployment strategy. **Goal:** Automate reliably. **Tasks:**
    1.  **CI Pipeline:** Design stages (Lint, Unit Tests, Integration Tests, Security Scan, Build Docker Image, Push Registry, Generate OpenAPI Spec) in `@documentation/ops/cicd_pipeline.md`. Use GitHub Actions (`@.github/workflows/ci.yaml`).
    2.  **CD Strategy:** Define deployment (Rolling update/Blue/Green) for staging/prod. Describe rollback. Document in `@documentation/ops/deployment_strategy.md`.
    3.  **Containerization:** Create `Dockerfile`, `.dockerignore`. Use multi-stage builds.
    4.  **Infrastructure:** Outline infra (Kubernetes, managed DB/Cache/Queue) in `@documentation/ops/infrastructure.md`. Plan IaC (Terraform in `@infrastructure/terraform/`).
    5.  **(UNIQUE) Database Migration Handling:** Detail how Alembic migrations are run safely during deployment (e.g., pre-deploy step, separate job, handling locks). Document in `@documentation/ops/database_migrations.md`.
    """,
    """
    **(Implementation - DevOps Engineer)** Create initial `Dockerfile`, `.dockerignore`. Setup basic linting (`flake8`, `black`, `isort`) configs and script (`@scripts/lint.sh`). Create placeholder `@.github/workflows/ci.yaml` with lint stage.
    """,

    # --- Security Hardening (Security Engineer) ---
    """
    **(Implementation - Security Engineer)** Implement foundational web security measures. **Goal:** Mitigate common vulnerabilities. **Tasks:**
    1.  **Security Headers:** Implement middleware (`@src/middleware/security_headers.py`) for HSTS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, basic CSP.
    2.  **Input Validation:** Confirm Pydantic models are used consistently at API boundaries. Document in `@documentation/security/input_validation.md`.
    3.  **Rate Limiting:** Implement middleware (`@src/middleware/rate_limiter.py`) using `slowapi`. Configure defaults in `@config/settings.py`. Ensure tenant/user aware limits possible.
    4.  **Dependency Scanning:** Add `safety` check script (`@scripts/security_check.sh`) and integrate into CI pipeline (`@.github/workflows/ci.yaml`).
    5.  **(UNIQUE) Secrets Management:** Define strategy for managing secrets (API keys, DB creds) - e.g., HashiCorp Vault, AWS Secrets Manager, encrypted environment variables. Document setup and access patterns in `@documentation/security/secrets_management.md`. Outline integration in `@config/settings.py` loader.
    """,

    # --- Reporting & Analytics Engine ---
    """
    **(Design - Data Engineer / Analyst)** As the **Data Engineer**, design a flexible Reporting and Analytics engine. **Goal:** Allow internal users (and potentially tenants) to generate insights from application data. **Tasks:**
    1.  **Reporting Data Source:** Decide source: Direct queries on primary DB (risk performance impact), Read Replica, or dedicated Data Warehouse/Data Lake populated via ETL/CDC. Justify choice in `@documentation/features/analytics_architecture.md`.
    2.  **Report Definition:** Define how reports are specified (e.g., Pre-defined reports via code, User-defined reports via configuration/UI). If user-defined, design a schema/model for report definitions (`@database/schemas/reporting_schema.sql`, `@src/models/report_definition.py`). Consider tenant access control.
    3.  **Query Engine:** Outline the component (`@src/lib/reporting/query_engine.py`) responsible for taking a report definition, generating the appropriate SQL/query against the data source, and executing it. Ensure security (SQL injection prevention, tenant data isolation).
    4.  **API Endpoints:** Define API endpoints (`@src/endpoints/reports.py`) for listing available reports, triggering report generation (sync/async), and fetching results. Ensure tenant access control.
    5.  **Result Caching:** Implement tenant-aware caching for report results (`@src/lib/reporting/cache.py`).
    6.  **Visualization (Optional):** Plan integration with a visualization library/tool if reports need graphical representation via API or frontend.
    7.  **Documentation:** Document the reporting architecture, how to define reports, and API usage in `@documentation/features/reporting.md`.
    """,

    # --- Developer Experience & Tooling ---
    """
    **(Design - Developer Advocate / Tooling Engineer)** As the **Developer Experience Engineer**, focus on making the platform easy to use and integrate with. **Goal:** Enhance productivity for internal and external developers. **Tasks:**
    1.  **API Client SDK Generation:** Plan automation for generating API client SDKs based on the OpenAPI specification using tools like `openapi-generator`. Create script `@scripts/generate_sdks.sh`.
    2.  **CLI Tool:** Design a CLI (`@tools/cli/main.py`) for common administrative and user tasks (managing users, tenants, API keys, jobs, reports) interacting with the API. Use `typer` or `click`.
    3.  **Sandbox Environment:** Document setup and usage of a dedicated sandbox environment. Include instructions for populating test data (`@scripts/seed_sandbox.py`).
    4.  **Postman/Insomnia Collection:** Automate generation or provide a curated collection based on the OpenAPI spec (`@documentation/api/postman_collection.json`).
    5.  **Contribution Guide:** Create a detailed `CONTRIBUTING.md` outlining setup, coding standards, testing, PR process, commit conventions.
    6.  **(UNIQUE) Interactive API Documentation:** Enhance API documentation (potentially generated from OpenAPI) with interactive "Try it out" features (e.g., using Swagger UI, Redoc interactive elements). Ensure authentication handling (API keys, OAuth) is integrated.
    """,
    """
    **(Implementation - Developer Advocate / Tooling Engineer)** Create the basic structure for the CLI tool using `typer` in `@tools/cli/main.py` with placeholder commands for user and tenant management. Create the `CONTRIBUTING.md` file with standard sections.
    """,

    # --- Final Documentation & Review ---
    """
    **(Docs - Technical Writer / API Architect)** Generate/Update the OpenAPI specification (`@src/schemas/openapi.yaml` or generated dynamically). **Role:** Ensure API documentation accuracy and completeness. Validate the spec. Ensure documentation includes multi-tenancy, localization, and other unique features.
    """,
    """
    **(Docs - Technical Writer)** Create/Update the main `README.md`. **Role:** Clear entry point. Include: Overview, links to Architecture, Multi-Tenancy, Setup Guide, API Docs, Contribution Guide, CLI Tool docs, Reporting features.
    """,
    """
    **(Review - System Architect / Tech Lead)** Conduct final review of design/plan. **Goal:** Ensure consistency, quality, completeness. Check: Naming, Auth patterns, Error handling, Pagination/Filtering, Separation of concerns, Test coverage plan, Documentation plan (including all core and unique features). Provide feedback. Document review summary in `@documentation/reviews/final_design_review.md`.
    """
]

async def send_prompt_to_cursor(prompt: str):
    """
    Connects to running Cursor instance, finds chat input, sends prompt.
    Prioritizes Send button click, includes focus, improved waits, and error handling.
    Returns True on success, False on failure.
    """
    context = None
    browser = None
    page = None
    screenshot_path = None  # Initialize screenshot path

    CURSOR_DEBUG_URL = get_websocket_debugger_url()
    if not CURSOR_DEBUG_URL:
        logging.warning("Cannot attempt prompt sending without a valid WebSocket debugger URL.")
        return False  # Return False to indicate failure

    # Label for screenshots on failure
    timestamp_str = datetime.now().strftime('%Y%m%d_%H%M%S')

    async with async_playwright() as p:
        try:
            logging.info(f"Connecting to Cursor debugging interface at {CURSOR_DEBUG_URL} ...")
            browser = await p.chromium.connect_over_cdp(CURSOR_DEBUG_URL, timeout=20000)
            logging.info("Connected to Browser.")
            await asyncio.sleep(1)  # Allow contexts to initialize

            if not browser.contexts:
                logging.error("No browser contexts found.")
                return False
            context = browser.contexts[0]
            logging.info(f"Using browser context: {context}")

            potential_pages = context.pages
            if not potential_pages:
                logging.error("No pages found in the context.")
                return False

            logging.info(f"Found {len(potential_pages)} pages. Attempting to identify the main Cursor chat page...")
            target_page = None
            for p_check in reversed(potential_pages):  # Check newer pages first
                if p_check.is_closed():
                    continue
                try:
                    page_url = p_check.url
                    page_title = await p_check.title()
                    logging.debug(f"Checking page: Title='{page_title}', URL='{page_url}'")
                    # Check for chat input existence
                    await p_check.locator(f"xpath={CHAT_INPUT_XPATH}").wait_for(state="attached", timeout=1500)
                    target_page = p_check
                    logging.info(f"Selected page via element check: Title='{page_title}' (URL: {page_url})")
                    break
                except Exception as find_err:
                    logging.debug(f"Page '{page_title or 'unknown'}' check failed: {find_err}")
                    continue

            if not target_page:
                logging.error("Could not identify a suitable Cursor chat page containing the input element.")
                # Log available pages might help debug which pages *were* found
                return False
            page = target_page

            logging.info(f"Locating chat input via XPath: {CHAT_INPUT_XPATH}")
            chat_input = page.locator(f"xpath={CHAT_INPUT_XPATH}")
            await chat_input.wait_for(state="visible", timeout=25000)
            logging.info("Chat input located and visible.")

            logging.info(f"Focusing on chat input...")
            await chat_input.focus()  # Explicitly focus

            logging.info(f"Filling prompt ({len(prompt)} chars)...")
            await chat_input.fill(prompt)
            await asyncio.sleep(1)  # Increased pause after filling

            # --- Submission Logic ---
            submission_successful = False

            # **Attempt 1: Click Send Button**
            logging.info("Attempting submission: Clicking Send Button...")
            send_button = page.locator(f"xpath={SEND_BUTTON_XPATH}")
            try:
                # Wait for button to be visible and implicitly enabled for click
                await send_button.wait_for(state="visible", timeout=15000)  # Increased wait
                await send_button.click(timeout=8000)  # Increased click timeout
                logging.info("Clicked the send button successfully.")
                await asyncio.sleep(3)  # Increased pause after click
                submission_successful = True
            except Exception as e_click:
                logging.warning(f"Failed to click Send button: {e_click}. Will attempt Enter press.")
                # Take screenshot here if button click fails
                screenshot_path = os.path.join(SCREENSHOT_DIR, f"error_button_click_failed_{timestamp_str}.png")
                await page.screenshot(path=screenshot_path)
                logging.info(f"Screenshot captured on button click failure: {screenshot_path}")
                submission_successful = False

            # **Attempt 2: Press Enter (Fallback)**
            if not submission_successful:
                logging.info("Attempting submission fallback: Pressing Enter...")
                try:
                    # Ensure focus again just before pressing Enter
                    await chat_input.focus()
                    await chat_input.press("Enter")
                    logging.info("Pressed Enter successfully as fallback.")
                    await asyncio.sleep(3)  # Increased pause after Enter
                    submission_successful = True
                except Exception as e_enter:
                    logging.error(f"Failed to press Enter as fallback: {e_enter}", exc_info=True)
                    # Take screenshot if Enter also fails
                    screenshot_path = os.path.join(SCREENSHOT_DIR, f"error_enter_press_failed_{timestamp_str}.png")
                    await page.screenshot(path=screenshot_path)
                    logging.info(f"Screenshot captured on Enter press failure: {screenshot_path}")
                    submission_successful = False  # Explicitly failed

            # --- Check Result ---
            if submission_successful:
                logging.info("Prompt submission command issued successfully.")
                processing_wait = 25  # Further increased wait for Cursor processing
                logging.info(f"Waiting {processing_wait} seconds for Cursor to potentially process...")
                await asyncio.sleep(processing_wait)
                return True  # Indicate success
            else:
                logging.error("Both Send button click and Enter press failed to submit the prompt.")
                # Screenshot should have been taken in the specific failure block
                return False  # Indicate failure

        except Exception as e:
            logging.error(f"An unexpected error occurred during Playwright automation: {e}", exc_info=True)
            if page and not page.is_closed():
                try:
                    # Capture generic error screenshot if not already captured
                    if not screenshot_path:
                        screenshot_path = os.path.join(SCREENSHOT_DIR, f"error_playwright_generic_{timestamp_str}.png")
                        await page.screenshot(path=screenshot_path)
                        logging.info(f"Generic error screenshot saved to {screenshot_path}")
                except Exception as ss_err:
                    logging.error(f"Failed to take screenshot on generic error: {ss_err}")
            return False  # Indicate failure
        finally:
            if browser and browser.is_connected():
                logging.info("Closing browser connection...")
                await browser.close()
            else:
                logging.info("Browser connection already closed or was not established.")

def get_websocket_debugger_url():
    """
    Fetch the correct webSocketDebuggerUrl from the running Cursor instance.
    Includes basic error handling for connection issues.
    """
    try:
        logging.info(f"Fetching WebSocket debugger URL from {CDP_VERSION_URL} ...")
        resp = requests.get(CDP_VERSION_URL, timeout=5) # Increased timeout slightly
        resp.raise_for_status() # Raises HTTPError for bad responses (4xx or 5xx)
        version_info = resp.json()
        ws_url = version_info.get("webSocketDebuggerUrl")
        if not ws_url:
            logging.error(f"webSocketDebuggerUrl not found in response: {version_info}")
            raise ValueError("webSocketDebuggerUrl not found in /json/version response.")
        # Optional: Log more version info for debugging if needed
        # logging.info(f"Cursor Version Info: {version_info}")
        logging.info(f"Found webSocketDebuggerUrl: {ws_url}")
        return ws_url
    except requests.exceptions.Timeout:
        logging.error(f"Timeout connecting to {CDP_VERSION_URL}. Is Cursor running with debugging enabled?")
        print(f"Error: Timeout connecting to {CDP_VERSION_URL}. Make sure Cursor is running with --remote-debugging-port=9222.")
        return None
    except requests.exceptions.ConnectionError:
        logging.error(f"Connection refused connecting to {CDP_VERSION_URL}. Is Cursor running with debugging enabled?")
        print(f"Error: Connection refused at {CDP_VERSION_URL}. Make sure Cursor is running with --remote-debugging-port=9222.")
        return None
    except requests.exceptions.RequestException as e:
        logging.error(f"Request failed for {CDP_VERSION_URL}: {e}")
        print(f"Error: Failed to fetch debugger URL ({e}). Make sure Cursor is running with --remote-debugging-port=9222 and {CDP_VERSION_URL} is accessible.")
        return None
    except Exception as e: # Catch other potential errors like JSON parsing
        logging.error(f"An unexpected error occurred fetching webSocketDebuggerUrl: {e}", exc_info=True)
        print(f"Error: An unexpected error occurred fetching debugger URL. Check logs.")
        return None

async def run_bulk_prompts(prompts_to_run, interval_seconds=180):
    """
    Manages the sending of prompts in bulk with delays and retries.
    Uses the robust `send_prompt_to_cursor` function.
    """
    total_prompts = len(PROMPTS) # Use total number for logging index
    try:
        # Find the original 1-based index of the first prompt in the sublist
        initial_start_index = PROMPTS.index(prompts_to_run[0]) + 1
    except ValueError:
        # This should ideally not happen if prompts_to_run is a slice of PROMPTS
        logging.error("Could not determine start index. Using sequence number.")
        initial_start_index = 1 # Fallback, logging will use sequence number

    current_prompt_number = initial_start_index

    for idx, prompt in enumerate(prompts_to_run):
        log_index = current_prompt_number # Log the original index relative to the full PROMPTS list
        logging.info(f"--- Starting Prompt {log_index}/{total_prompts} (Sequence {idx+1}/{len(prompts_to_run)}) ---")
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Sending prompt {log_index}/{total_prompts}...")
        logging.info(f"Prompt {log_index}/{total_prompts} Content Snippet:\n{prompt[:500]}...") # Log start of prompt

        max_retries = 2
        attempt = 0
        success = False
        while attempt <= max_retries and not success:
            if attempt > 0:
                retry_delay = 30 * attempt # Exponential backoff (sort of)
                logging.warning(f"Retrying prompt {log_index} (Attempt {attempt+1}/{max_retries+1}) after {retry_delay} seconds...")
                print(f"Retrying prompt {log_index} (Attempt {attempt+1}/{max_retries+1}) in {retry_delay}s...")
                await asyncio.sleep(retry_delay)

            attempt += 1
            try:
                # Call the robust send function
                success = await send_prompt_to_cursor(prompt) # This now returns True/False
                if success:
                    logging.info(f"Prompt {log_index} sent successfully on attempt {attempt}.")
                    print(f"Prompt {log_index} sent successfully.")
                else:
                    # send_prompt_to_cursor returning False means an error occurred within it (logged there)
                    logging.error(f"Prompt {log_index} failed to send on attempt {attempt} (send_prompt_to_cursor returned False).")
                    if attempt > max_retries:
                         print(f"Error: Prompt {log_index} failed after {attempt} attempts. Check logs.")

            except Exception as e:
                # This catches unexpected errors *calling* send_prompt_to_cursor itself
                logging.error(f"Unexpected exception while calling send_prompt_to_cursor for prompt {log_index}, attempt {attempt}: {e}", exc_info=True)
                success = False # Ensure success is false
                if attempt > max_retries:
                     print(f"Error: Prompt {log_index} failed due to an unexpected error after {attempt} attempts. Check logs.")

        if not success:
            logging.critical(f"PROMPT {log_index} FAILED PERMANENTLY AFTER {max_retries + 1} ATTEMPTS.")
            print(f"CRITICAL: Prompt {log_index} could not be sent. Check logs. Skipping to next prompt.")
            # Optionally add a longer pause here if failures are frequent
            # await asyncio.sleep(60)

        logging.info(f"--- Finished Processing Prompt {log_index}/{total_prompts} ---")
        current_prompt_number += 1 # Increment original index counter

        # Wait before the *next* prompt, only if it's not the last one
        is_last_prompt_in_sequence = (idx == len(prompts_to_run) - 1)
        if not is_last_prompt_in_sequence:
            logging.info(f"Waiting {interval_seconds} seconds before next prompt...")
            estimated_next_time = time.strftime('%H:%M:%S', time.localtime(time.time() + interval_seconds))
            print(f"Waiting {interval_seconds} seconds (until approx. {estimated_next_time}) before next prompt...")
            await asyncio.sleep(interval_seconds)

    print(f"Finished processing batch of {len(prompts_to_run)} prompts.")
    logging.info(f"Finished processing batch of {len(prompts_to_run)} prompts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Send predefined prompts in bulk to the Cursor chat assistant via remote debugging.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter # Show default values in help
        )
    # Only arguments relevant to bulk mode are kept
    parser.add_argument("--interval", type=int, default=180,
                        help="Interval in seconds between sending prompts.")
    parser.add_argument("--start-index", type=int, default=1,
                        help="1-based index of the prompt in the list to start sending from.")

    args = parser.parse_args()

    if args.start_index < 1 or args.start_index > len(PROMPTS):
        print(f"Error: --start-index ({args.start_index}) must be between 1 and {len(PROMPTS)}.")
        logging.error(f"Invalid start index provided: {args.start_index}. Max index is {len(PROMPTS)}.")
    else:
        # Select the slice of prompts to send based on start_index
        prompts_to_send = PROMPTS[args.start_index-1:]
        num_to_send = len(prompts_to_send)
        total_num = len(PROMPTS)

        print(f"Bulk mode starting: Sending {num_to_send} prompts (from index {args.start_index} of {total_num})")
        print(f"Interval between prompts: {args.interval} seconds.")
        logging.info(f"Starting bulk prompts. Total in list: {total_num}, Sending: {num_to_send}, Start Index: {args.start_index}, Interval: {args.interval}s")

        # Run the async bulk sending function
        try:
            asyncio.run(run_bulk_prompts(prompts_to_send, args.interval))
        except KeyboardInterrupt:
            print("\nBulk processing interrupted by user.")
            logging.warning("Bulk processing interrupted by user.")
        except Exception as main_err:
            print(f"\nAn unexpected error occurred in the main execution: {main_err}")
            logging.critical(f"An unexpected error occurred in the main execution: {main_err}", exc_info=True)

        logging.info("Script finished.")
        print("Script finished.")