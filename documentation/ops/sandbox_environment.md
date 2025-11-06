# Sandbox Environment

This document describes the purpose, setup, and usage of the dedicated Sandbox environment for the Multi-Tenant SaaS API.

## Purpose

The Sandbox environment provides an isolated instance of the application stack (API, database, cache, etc.) intended for:

*   **Development & Testing:** Allows developers to test new features, API changes, and integrations without affecting Staging or Production.
*   **Exploration:** Provides a safe space for internal users or external developers (if applicable) to experiment with the API.
*   **Demonstrations:** Can be used for demonstrating application features.

## Architecture

The Sandbox environment should mirror the Production/Staging architecture as closely as feasible, but potentially with scaled-down resources.

*   **Deployment:** Can be deployed using Docker Compose for local development or a dedicated Terraform configuration within the `@infrastructure/terraform/environments/sandbox` directory (if a shared cloud sandbox is desired).
*   **Database:** Uses its own isolated database instance, separate from Staging/Production.
*   **Dependencies:** Connects to sandbox or mock versions of any external services.
*   **Data:** Populated with non-sensitive test data. **No Production data should ever be used in the Sandbox.**

## Setup (Example using Docker Compose)

*(This section assumes a local Docker Compose setup. Adapt if using Terraform.)*

1.  **Prerequisites:** Docker and Docker Compose installed.
2.  **Configuration:**
    *   A `docker-compose.sandbox.yml` file (or similar) should define the services (API, Postgres DB, Redis Cache).
    *   An `.env.sandbox` file should contain specific configuration for the sandbox (e.g., database connection string pointing to the Compose service, dummy API keys, `APP_ENV=development`).
3.  **Build Images:** `docker compose -f docker-compose.sandbox.yml build`
4.  **Start Services:** `docker compose -f docker-compose.sandbox.yml up -d`
5.  **Database Migrations:** Run migrations against the sandbox database:
    ```bash
    # Example: Run alembic within the running api container
    docker compose -f docker-compose.sandbox.yml exec api alembic upgrade head
    ```
6.  **Seed Data:** Run the seeding script (see below).

## Seeding Test Data

A script is provided to populate the Sandbox environment with initial test data.

*   **Script:** `@scripts/seed_sandbox.py`
*   **Purpose:** Creates sample tenants, users, API keys, products, etc., to make the environment usable for testing immediately after setup.
*   **Usage:**
    ```bash
    # Ensure the Sandbox API is running
    # Set necessary environment variables for the script 
    # (e.g., SANDBOX_API_URL, SANDBOX_ADMIN_API_KEY)
    python @scripts/seed_sandbox.py
    ```
    *(Alternatively, the script could be run within the Docker container)*

## Access

*   **API URL:** Typically `http://localhost:8000` (or the port mapped by Docker Compose).
*   **Credentials:** Use pre-defined credentials created by the seeding script or specific sandbox user accounts.

## Maintenance

*   The Sandbox database may be reset periodically.
*   Keep the Sandbox deployment configuration (Compose/Terraform) updated with changes made to the main application stack. 