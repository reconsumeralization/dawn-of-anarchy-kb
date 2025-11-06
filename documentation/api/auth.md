# Authentication and Authorization API

This document details the authentication (AuthN) and authorization (AuthZ) mechanisms used by the Multi-Tenant SaaS API.

## Table of Contents

- [Overview](#overview)
- [Database Schema](#database-schema)
- [Data Models](#data-models)
- [Authentication Flows](#authentication-flows)
  - [User Password Login](#user-password-login)
  - [OAuth 2.0](#oauth-20)
    - [Authorization Code Grant (with PKCE)](#authorization-code-grant-with-pkce)
    - [Client Credentials Grant](#client-credentials-grant)
    - [Refresh Token Grant](#refresh-token-grant)
  - [API Keys](#api-keys)
- [Role-Based Access Control (RBAC)](#role-based-access-control-rbac)
  - [Permissions (`resource:action:scope`)](#permissions-resourceactionscope)
  - [Roles (Tenant-Scoped)](#roles-tenant-scoped)
  - [Implementation Details](#rbac-implementation-details)
- [Session Management](#session-management)
  - [JWT Strategy](#jwt-strategy)
  - [Server-Side Session Strategy](#server-side-session-strategy)
  - [Session Lifecycle](#session-lifecycle)
- [Security Best Practices](#security-best-practices)
- [Error Codes](#error-codes)
- [Localization](#localization)
- [Cross-References](#cross-references)

## Overview

The platform employs a robust, tenant-aware authentication and authorization system designed to support various access methods (user login, programmatic API keys, OAuth2 for third-party apps) while enforcing strict data isolation between tenants.

Key goals include:

*   **Security:** Strong password hashing (Argon2id), secure key/secret handling, protection against common web vulnerabilities.
*   **Flexibility:** Support for multiple authentication methods and a granular Role-Based Access Control (RBAC) system.
*   **Multi-Tenancy:** Strict enforcement of tenant boundaries at the database and application layers.
*   **Extensibility:** Ability to add custom roles, permissions, and potentially integrate with external identity providers (IdPs) in the future.
*   **Auditability:** Tracking significant authentication and authorization events.

## Database Schema

The core authentication and authorization data is stored in the PostgreSQL database. The schema is defined in [`@database/schemas/auth_schema.sql`](../../database/schemas/auth_schema.sql) and includes the following main tables:

*   `permissions`: Defines granular actions (`resource:action:scope`).
*   `roles`: Tenant-specific collections of permissions.
*   `role_permissions`: Links roles to permissions.
*   `users`: Tenant-specific user accounts with hashed credentials and MFA details.
*   `user_roles`: Links users to their assigned roles within a tenant.
*   `api_keys`: Tenant-specific API keys for programmatic access, with hashed keys and associated scopes.
*   `oauth_clients`: Tenant-specific registration details for OAuth2 client applications.
*   `oauth_authorization_codes`: Temporary storage for codes used in the OAuth2 Authorization Code flow.
*   `oauth_refresh_tokens`: Stores refresh tokens linked to users and clients.
*   `sessions`: Server-side session storage for stateful user sessions.

Key design principles enforced by the schema:

*   **Tenant Isolation:** All relevant tables include a `tenant_id` column. Foreign keys and application logic must prevent cross-tenant data access.
*   **UUIDs:** Primary keys use UUIDs for better scalability and distribution.
*   **Hashing:** Passwords (`users.hashed_password`), API keys (`api_keys.hashed_key`), OAuth client secrets (`oauth_clients.hashed_client_secret`), and OAuth tokens (`oauth_authorization_codes.code_hash`, `oauth_refresh_tokens.token_hash`) are securely hashed (e.g., using Argon2id where appropriate for passwords/secrets, or SHA256 for non-reversible lookup hashes like tokens).
*   **Soft Deletes:** `deleted_at` columns allow for recoverable deletion of records (e.g., users, roles, keys).
*   **Audit Columns:** `created_at` and `updated_at` track record modifications.

*(Refer to [`@database/schemas/auth_schema.sql`](../../database/schemas/auth_schema.sql) for full DDL, constraints, and comments.)*

## Data Models

Pydantic models define the data structures used for API requests, responses, and internal representation. These models provide data validation, serialization, and documentation generation for the OpenAPI specification.

Key models are defined in:

*   [`@src/permissions/models.py`](../../src/permissions/models.py): Contains models for `Permission` and `Role`.
*   [`@src/auth/models.py`](../../src/auth/models.py): Contains models for `User`, `APIKey`, `OAuthClient`, `Session`, `Token`, and related structures.

These models mirror the database schema structure but are tailored for API usage:

*   Sensitive fields (e.g., `hashed_password`, `hashed_key`, `mfa_secret`) are excluded from default API responses.
*   Separate models often exist for `Create`, `Update`, and Response (`*`, `*InDB`, etc.) representations.
*   Relationships are represented (e.g., a `User` model might include a list of assigned `RoleBrief` models).
*   Validation rules (e.g., email format, password length) are applied.
*   Clear descriptions and examples are provided for OpenAPI documentation.

*(Refer to the linked source files for detailed model definitions.)*

## Authentication Flows

Multiple methods are provided for authenticating users and applications.

### User Password Login

Standard username (email) and password login for interactive users.

1.  **Request:** Client POSTs `{ "username": "user@example.com", "password": "user_password" }` to `/auth/login` (or similar endpoint).
2.  **Verification:** Server verifies the email and password against the `users` table using the configured password hasher (e.g., Argon2id via [`@src/auth/password_hasher.py`](../../src/auth/password_hasher.py)). Tenant context might be derived from the email domain or a separate `tenant_identifier` field if emails aren't globally unique.
3.  **Session Creation:** If credentials are valid, the server creates a session:
    *   **Server-Side (Recommended for Web):** Generates a secure session ID, stores session data in Redis/`sessions` table, and returns the session ID in a secure HttpOnly cookie.
    *   **JWT (Alternative/API):** Generates a JWT access token (and optionally a refresh token) containing user/tenant/role/permission claims.
4.  **Response:** Returns success status, potentially user information, and either sets the session cookie or returns the JWT(s).
5.  **Error Handling:** Returns standard errors for `AUTHENTICATION_FAILED`, `TENANT_NOT_FOUND`, `VALIDATION_ERROR`, etc. See [Error Codes](#error-codes).

**Example Request/Response:**

See the `login` section in [`data/auth_examples.json`](../../data/auth_examples.json) for detailed request/response examples, including success and error cases.

```json
// Example Success Request (from auth_examples.json)
{
  "username": "existing.user@example.com",
  "password": "correctP@ssw0rd"
}

// Example Success Response (from auth_examples.json)
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "def456...",
  "token_type": "bearer"
}
```

### OAuth 2.0

Standard framework for delegated authorization, allowing third-party applications to access resources on behalf of a user or act autonomously.

*   **Client Registration:** Clients must be registered first (see `oauth_clients` table and [`@src/auth/models.py#OAuthClient`](../../src/auth/models.py)).
*   **Endpoints:** Requires standard OAuth2 endpoints (e.g., `/oauth/authorize`, `/oauth/token`).

#### Authorization Code Grant (with PKCE)

Recommended flow for web applications and public clients (e.g., SPAs, mobile apps) to obtain tokens on behalf of a user.

1.  **Client Initiates:** Client redirects the user's browser to the `/oauth/authorize` endpoint with parameters: `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `code_challenge`, `code_challenge_method=S256`.
2.  **User Authentication:** Server authenticates the user (if not already logged in via existing session).
3.  **User Consent:** Server prompts the user to authorize the client for the requested `scope`s.
4.  **Authorization Code:** If user grants consent, the server generates a short-lived, single-use authorization code, stores its hash and associated details (user, client, scopes, PKCE challenge) in `oauth_authorization_codes`, and redirects the user back to the client's `redirect_uri` with the `code` and original `state`.
5.  **Token Request:** Client sends a POST request from its backend to the `/oauth/token` endpoint with: `grant_type=authorization_code`, `code`, `redirect_uri`, `client_id`, `client_secret` (for confidential clients), `code_verifier` (PKCE).
6.  **Token Issuance:** Server verifies the `code` (checking hash, expiry, client match), validates the `code_verifier` against the stored `code_challenge` (PKCE), verifies the `client_secret` (if applicable), and if valid, issues an access token (JWT) and optionally a refresh token. The authorization code is invalidated.
7.  **Error Handling:** Uses standard OAuth2 error responses (e.g., `invalid_request`, `unauthorized_client`, `access_denied`, `invalid_grant`).

#### Client Credentials Grant

Used for machine-to-machine authentication where a client requests access based on its own credentials (client ID and secret), not on behalf of a user.

1.  **Token Request:** Client POSTs to `/oauth/token` with: `grant_type=client_credentials`, `client_id`, `client_secret`, `scope` (optional).
2.  **Token Issuance:** Server validates `client_id` and `client_secret`, checks if the grant type is allowed for the client, verifies requested `scope`s are permitted for the client, and issues an access token (JWT) representing the client itself (no user context).
3.  **Use Case:** Suitable for trusted backend services needing access to the API.

#### Refresh Token Grant

Used to obtain a new access token when the current one expires, without requiring the user to re-authenticate.

1.  **Token Request:** Client POSTs to `/oauth/token` with: `grant_type=refresh_token`, `refresh_token`, `client_id`, `client_secret` (for confidential clients), `scope` (optional, cannot exceed original scope).
2.  **Token Issuance:** Server verifies the `refresh_token` (checking hash against `oauth_refresh_tokens`, expiry, revocation status, client match), and if valid, issues a new access token (and potentially a new refresh token, rotating the old one).
3.  **Security:** Refresh tokens must be stored securely by the client. Implement refresh token rotation for better security.

**Example Request/Response:**

See the `refresh` section in [`data/auth_examples.json`](../../data/auth_examples.json).

### API Keys

For simpler programmatic access, especially for server-to-server integrations or scripts.

1.  **Generation:** Users with appropriate permissions can generate API keys via the API/UI. A unique key prefix and the raw secret key are generated. The raw key is **shown only once**. The server stores the `key_prefix` and a **hash** of the raw key in the `api_keys` table.
2.  **Authentication:** Client includes the raw API key in the `Authorization` header (e.g., `Authorization: Bearer sk_live_xxxxxxxxxxx`) or potentially a custom header.
3.  **Verification:** Server extracts the key prefix and the provided raw key.
    *   Looks up the `api_keys` record by the unique `key_prefix`.
    *   Hashes the provided raw key using the same method as during generation.
    *   Performs a timing-safe comparison between the provided key's hash and the stored `hashed_key`.
    *   Checks key status (must be `active`), expiry, and associated `tenant_id`.
4.  **Authorization:** Permissions are determined by the `scopes` associated with the API key in the database.
5.  **Rotation/Revocation:** Keys can be revoked by setting their `status` to `revoked` (soft delete via `deleted_at`). Users should be encouraged to rotate keys periodically.
6.  **Auditing:** Log API key creation, revocation, and usage (updating `last_used_at`).

**(Note: API Key request/response examples are conceptual and depend on specific endpoint implementation, but the verification flow is key.)**

## Role-Based Access Control (RBAC)

The platform utilizes a flexible, tenant-aware RBAC system to manage user and API key permissions.

### Permissions (`resource:action:scope`)

Permissions represent the most granular level of access control. They are defined system-wide (but referenced within tenant-specific roles) using a three-part structure:

*   **Resource:** The entity the permission applies to (e.g., `product`, `order`, `user`, `tenant_settings`). Use lowercase snake_case.
*   **Action:** The operation being performed on the resource (e.g., `create`, `read`, `update`, `delete`, `list`, `approve`, `manage_billing`). Use lowercase snake_case.
*   **Scope:** Defines the boundary or context of the action:
    *   `own`: Applies only to resources directly owned by the user (e.g., `order:read:own`).
    *   `tenant`: Applies to all relevant resources within the user's tenant (e.g., `product:read:tenant`).
    *   `any`: Applies globally (use with extreme caution, typically only for super-admin roles, e.g., `system:manage:any`).
    *   *Custom Scopes:* Potentially define other scopes like `department`, `team` if needed in the future.

**Examples:**

*   `product:create:tenant`: Allows creating products within the tenant.
*   `order:update:own`: Allows updating orders created by the user.
*   `user:list:tenant`: Allows listing users within the tenant.
*   `billing:manage:tenant`: Allows managing billing settings for the tenant.

Permissions are defined in the `permissions` table. See [`@src/permissions/models.py`](../../src/permissions/models.py) for the `Permission` model.

### Roles (Tenant-Scoped)

Roles are collections of permissions assigned to users or API keys within a specific tenant.

*   **Tenant-Specific:** Roles are always defined within the context of a tenant (`roles.tenant_id`). A role named "Admin" in Tenant A is distinct from an "Admin" role in Tenant B.
*   **Composition:** Each role contains a list of references to permissions defined in the `permissions` table (via the `role_permissions` junction table).
*   **System Roles:** The system may provide default roles (e.g., "Admin", "Member") marked with `is_system_role=True`. These might have restricted editability.
*   **Custom Roles:** Tenants should be able to define their own custom roles by selecting from the available permissions.
*   **Hierarchy (Optional):** The schema includes an optional `parent_role_id` to support hierarchical roles (where a child role inherits permissions from its parent), although the enforcement logic needs careful implementation.

See [`@src/permissions/models.py`](../../src/permissions/models.py) for the `Role` model.

### RBAC Implementation Details

*   **Assignment:** Users are assigned roles via the `user_roles` table. API keys can potentially be assigned roles or directly list permission strings in their `scopes` field.
*   **Enforcement:** Authorization checks typically occur in API endpoints or middleware.
    *   A decorator or dependency function (e.g., `Depends(require_permission("product:read:tenant"))`) can check if the authenticated user/key possesses the required permission.
    *   The check involves:
        1.  Getting the user/key's assigned roles.
        2.  Collecting all permissions associated with those roles (potentially traversing hierarchy if implemented).
        3.  Checking if the required permission string exists in the collected set.
        4.  For scopes like `:own`, additional application logic is needed to compare the resource owner ID with the current user ID.
*   **Caching:** Resolved permissions for a user/session can be cached (e.g., in Redis or within a JWT) to avoid repeated database lookups, but cache invalidation strategies are crucial when roles/permissions change.
*   **Migration:** As new features are added, new permissions will be created. A strategy is needed to add these new permissions to relevant existing system or custom roles, potentially requiring manual intervention or automated scripts during deployment.

## Session Management

Session management ensures that authenticated users remain recognized across multiple requests.
The platform supports two primary strategies:

1.  **Stateless JWTs:** Primarily used for API access, especially OAuth2 flows.
2.  **Stateful Server-Side Sessions:** Recommended for standard web application logins for better security and control.

### JWT Strategy

JSON Web Tokens (JWTs) are used as access tokens, particularly in OAuth2 flows and potentially for API key authentication responses (though API keys themselves are typically static).

*   **Signing Algorithm:** Uses a strong asymmetric (e.g., RS256, ES256) or symmetric (e.g., HS256) algorithm. Asymmetric is generally preferred if token validation needs to occur in multiple services without sharing a secret. The algorithm is configured via `settings.auth.jwt_algorithm`.
*   **Secret/Keys:** Uses `settings.auth.jwt_secret_key` (for symmetric) or corresponding public/private keys (for asymmetric).
*   **Payload Claims:** Includes standard and custom claims. See [`@src/auth/models.py#JWTPayload`](../../src/auth/models.py):
    *   `sub` (Subject): User ID.
    *   `tid` (Tenant ID): Tenant ID the user belongs to.
    *   `exp` (Expiration Time): Timestamp when the token expires.
    *   `iat` (Issued At): Timestamp when the token was issued.
    *   `jti` (JWT ID): Unique identifier for the token, useful for revocation lists (if needed).
    *   `roles`: List of role names assigned to the user.
    *   `perms`: List of resolved permission strings (`resource:action:scope`) for the user.
    *   `device_id` (Optional): Identifier for the device/client.
*   **Lifespan:** Access tokens have a short lifespan (e.g., 15-60 minutes) configured by `settings.auth.access_token_expire_minutes`.
*   **Refresh Tokens:** Long-lived refresh tokens (stored securely, potentially hashed in the `oauth_refresh_tokens` table) are used to obtain new access tokens without requiring re-authentication. See [Refresh Token Grant](#refresh-token-grant).
*   **Storage:** Clients typically store JWTs in memory or secure browser storage (HttpOnly cookies are preferred over localStorage for web clients).
*   **Revocation:** Revoking JWTs before expiry is challenging. Strategies include:
    *   Using very short access token lifetimes.
    *   Maintaining a revocation list (checked during validation) using the `jti` claim, often stored in a fast cache like Redis. This adds state back to the stateless concept.

### Server-Side Session Strategy

Recommended for interactive web logins. The server stores session data, and the client only holds a session ID cookie.

*   **Session ID:** A cryptographically secure random session ID is generated upon login.
*   **Client Storage:** The session ID is stored in a secure, HttpOnly, SameSite cookie on the client's browser.
*   **Server Storage:** Session data (user ID, tenant ID, IP address, user agent, expiry, last activity) is stored server-side, typically in a fast key-value store like Redis, keyed by the session ID. The `sessions` table provides a persistent backup or alternative storage mechanism if Redis is unavailable, though Redis is preferred for performance.
*   **Session Manager:** The logic is encapsulated in [`@src/sessions/session_manager.py`](../../src/sessions/session_manager.py) (or a similar module), handling creation, validation, retrieval, and invalidation.
*   **Security:** Protects against JWT leakage from client-side storage. Allows immediate session invalidation on the server (e.g., on password change, logout, detected compromise).
*   **Statefulness:** Requires server-side storage, potentially increasing infrastructure complexity compared to pure JWTs.

### Session Lifecycle

*   **Creation:** Sessions (JWT or server-side) are created upon successful authentication.
*   **Validation:** On each request, the session ID (cookie) or JWT (Bearer token) is validated.
    *   JWT: Check signature, expiry, revocation list (if used), extract claims.
    *   Server-Side: Verify session ID exists in store, is not expired, is not revoked, update last activity timestamp.
*   **Renewal:**
    *   JWT: Use refresh tokens to obtain new access tokens.
    *   Server-Side: Implement sliding expiration - update the `expires_at` timestamp upon user activity, extending the session lifetime.
*   **Expiration:** Sessions expire after a configured period of inactivity (server-side sliding expiration) or a fixed time (JWT `exp` claim, server-side absolute `expires_at`).
*   **Invalidation/Logout:**
    *   JWT: Add `jti` to revocation list (if used). Rely on short expiry.
    *   Server-Side: Delete the session record from the server-side store (e.g., Redis, `sessions` table) and clear the client-side cookie.
*   **Fixation:** Use techniques to prevent session fixation (e.g., regenerate session ID upon login).
*   **Concurrency:** Optionally limit the number of concurrent active sessions per user.
*   **Auditing:** Log session creation, termination, and potentially significant activities tied to a session ID.

## Security Best Practices

*   **Password Hashing:** Use Argon2id (via Passlib) for passwords and potentially OAuth client secrets. See [`@src/auth/password_hasher.py`](../../src/auth/password_hasher.py).
*   **Secret/Key Hashing:** Hash API keys and refresh tokens before storing (e.g., SHA256 or Argon2id depending on whether verification requires the raw secret).
*   **Transport Security:** Enforce TLS (HTTPS) for all API communication.
*   **Input Validation:** Rigorously validate all inputs using Pydantic models.
*   **Rate Limiting:** Apply rate limiting to authentication endpoints (`/login`, `/oauth/token`) and API key usage to prevent brute-force attacks. See [`@src/middleware/rate_limiter.py`](../../src/middleware/rate_limiter.py).
*   **Secure Cookies:** Use `HttpOnly`, `Secure`, `SameSite=Lax` (or `Strict`) attributes for session cookies.
*   **OAuth 2.0 Security:**
    *   Always use PKCE for Authorization Code flow with public clients.
    *   Use short-lived access tokens.
    *   Implement refresh token rotation and secure storage.
    *   Validate `redirect_uri` strictly against the registered list.
    *   Use the `state` parameter to prevent CSRF.
*   **API Key Security:**
    *   Display the raw key only once upon creation.
    *   Store only a hash of the key server-side.
    *   Use timing-safe comparisons for verification.
    *   Provide mechanisms for revocation and encourage rotation.
    *   Allow scoping keys to minimum required permissions.
*   **Tenant Isolation:** Double-check all database queries and logic to ensure strict tenant boundaries are enforced based on the authenticated user/key's `tenant_id`.
*   **MFA:** Implement Multi-Factor Authentication (e.g., TOTP) for user accounts.
*   **Audit Logging:** Log all significant security events (logins, logouts, token issuance, key creation/revocation, permission changes, failed attempts). See [`@src/lib/audit_logger.py`](../../src/lib/audit_logger.py).
*   **Dependency Scanning:** Regularly scan dependencies for vulnerabilities. See [`@scripts/security_check.sh`](../../scripts/security_check.sh).
*   **Security Headers:** Implement standard security headers (CSP, HSTS, X-Frame-Options, etc.). See [`@src/middleware/security_headers.py`](../../src/middleware/security_headers.py).

## Error Codes

Authentication and authorization errors return standard API error responses. Refer to the main [API Error Handling Strategy](error_handling.md) for the standard format.

Common AuthN/AuthZ specific error `code` values include:

*   `AUTHENTICATION_FAILED` (Status 401)
*   `AUTHORIZATION_FAILED` (Status 403)
*   `NOT_FOUND` (Status 404, e.g., for user or tenant lookup during auth)
*   `TENANT_NOT_FOUND` (Status 400/404)
*   `INVALID_REQUEST` (Status 400 - Often used for OAuth2 protocol errors)
*   `UNAUTHORIZED_CLIENT` (Status 401/403 - OAuth2 client error)
*   `INVALID_GRANT` (Status 400/401 - OAuth2 grant error, e.g., bad code/refresh token)
*   `INVALID_SCOPE` (Status 400 - OAuth2 scope error)
*   `MFA_REQUIRED` (Status 401/403 - Custom code indicating MFA step is needed)

## Localization

Error messages and descriptions related to roles and permissions should be localized where appropriate.

*   Use `description_key` fields in `roles` and `permissions` tables/models.
*   Leverage the localization framework ([`@src/lib/localization.py`](../../src/lib/localization.py)) to translate these keys based on the user's preferred locale (resolved via [`@src/middleware/locale_resolver.py`](../../src/middleware/locale_resolver.py)).
*   Ensure error responses returned by the API respect the `Accept-Language` header or user profile setting for the `error.message` field, falling back to defaults if a translation is unavailable.
*   Refer to `@data/core_concepts/response_templates_and_localization.json` (conceptual reference) for best practices on structuring localizable content.

## Cross-References

*   **Core Implementation:**
    *   Password Hashing: [`@src/auth/password_hasher.py`](../../src/auth/password_hasher.py)
    *   API Key Handling Logic: [`@src/auth/api_key_handler.py`](../../src/auth/api_key_handler.py) (Placeholder)
    *   Session Management: [`@src/sessions/session_manager.py`](../../src/sessions/session_manager.py)
    *   RBAC Check Logic: (To be implemented, likely in middleware/dependencies)
    *   OAuth2 Logic: (To be implemented, potentially using libraries like `Authlib`)
*   **Data Structures:**
    *   Database Schema: [`@database/schemas/auth_schema.sql`](../../database/schemas/auth_schema.sql)
    *   Auth Models: [`@src/auth/models.py`](../../src/auth/models.py)
    *   Permission/Role Models: [`@src/permissions/models.py`](../../src/permissions/models.py)
*   **Supporting Modules:**
    *   Error Handling: [`@documentation/api/error_handling.md`](error_handling.md), [`@src/exceptions/api_exceptions.py`](../../src/exceptions/api_exceptions.py)
    *   Localization: [`@documentation/features/localization.md`](../features/localization.md), [`@src/lib/localization.py`](../../src/lib/localization.py)
    *   Audit Logging: [`@documentation/security/audit_logging.md`](../security/audit_logging.md), [`@src/lib/audit_logger.py`](../../src/lib/audit_logger.py)
*   **API Examples:**
    *   [`data/auth_examples.json`](../../data/auth_examples.json) 