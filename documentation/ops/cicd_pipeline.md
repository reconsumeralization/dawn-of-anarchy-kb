# CI/CD Pipeline Design

This document outlines the Continuous Integration (CI) pipeline for the Multi-Tenant SaaS API, implemented using GitHub Actions.

## Goals

*   Ensure code quality and consistency.
*   Catch errors and regressions early.
*   Automate the build and testing process.
*   Produce container images ready for deployment.
*   Generate API documentation automatically.

## Trigger

The CI pipeline is triggered on:

*   Pushes to the `main` branch.
*   Pushes to `develop` or feature branches (e.g., `feat/*`).
*   Pull requests targeting the `main` or `develop` branches.

## Stages & Jobs

The pipeline consists of several sequential and parallel jobs within defined stages:

```mermaid
graph LR
    A[Push/PR Trigger] --> B(Setup Environment);
    B --> C{Lint & Format Check};
    B --> D(Unit Tests);
    B --> E(Integration Tests);
    C --> F(Security Scan);
    D --> F;
    E --> F;
    F --> G{Build Docker Image};
    G --> H{Push to Registry};
    G --> I(Generate OpenAPI Spec);

    subgraph Validate
        C;
        D;
        E;
    end

    subgraph Secure & Build
        F;
        G;
    end

    subgraph Publish
        H;
        I;
    end
```

**1. Setup Environment:**
    *   Checks out the code.
    *   Sets up Python environment (using specific version, e.g., 3.11).
    *   Installs dependencies (`pip install -r requirements.txt -r requirements-dev.txt`).
    *   Sets up Docker Buildx (if needed for multi-platform builds).

**2. Lint & Format Check (Parallel with Tests):**
    *   **Job:** `lint-format`
    *   **Tools:** `flake8`, `black --check`, `isort --check`
    *   **Action:** Runs linters and formatters to enforce code style and identify potential issues.

**3. Unit Tests (Parallel with Lint/Integration):**
    *   **Job:** `unit-tests`
    *   **Tool:** `pytest`
    *   **Action:** Executes unit tests located in `@tests/unit/`. Requires no external services.
    *   **Coverage:** Optionally generates and uploads code coverage reports (e.g., using `pytest-cov` and `codecov/codecov-action`).

**4. Integration Tests (Parallel with Lint/Unit):**
    *   **Job:** `integration-tests` (May depend on service setup in future)
    *   **Tool:** `pytest`
    *   **Action:** Executes integration tests located in `@tests/api/`. May require setting up dependent services (Database, Cache) using Docker Compose or test containers within the job.
    *   **Note:** Initially, this might be skipped or run against mock services until infrastructure is stable.

**5. Security Scan (Runs after Validate Stage):**
    *   **Job:** `security-scan`
    *   **Tools:** 
        *   `Trivy` (Image Scanning): Scans the built Docker image for known vulnerabilities (runs after Build).
        *   `Bandit` (SAST): Scans Python code for common security issues.
        *   Dependency Scanning: GitHub's built-in dependency scanning or tools like `pip-audit`.
    *   **Action:** Identifies potential security vulnerabilities in code and dependencies.

**6. Build Docker Image (Runs after Security Scan):**
    *   **Job:** `build-docker`
    *   **Tool:** `docker build` (using multi-stage `Dockerfile`)
    *   **Action:** Builds the production Docker image.
    *   **Tagging:** Tags the image with the Git SHA and potentially `latest` (on default branch pushes).

**7. Push to Registry (Runs after Build):**
    *   **Job:** `push-docker` (Conditional: Only on pushes to `main`/`develop`)
    *   **Tool:** `docker push`
    *   **Action:** Pushes the tagged Docker image to the container registry (e.g., Docker Hub, AWS ECR, GCP Artifact Registry).
    *   **Authentication:** Requires registry credentials stored securely (e.g., GitHub Secrets).

**8. Generate OpenAPI Spec (Runs after Build):**
    *   **Job:** `generate-openapi`
    *   **Action:** Runs a script or command within the built container (or CI environment) that leverages FastAPI's automatic OpenAPI generation (`app.openapi()`). Saves the resulting `openapi.json` as a build artifact.
    *   **Purpose:** Provides an up-to-date API specification for documentation, client generation, or downstream consumption.

## Artifacts

*   `openapi.json`: Generated API specification.
*   Coverage Reports (Optional): Test coverage data.
*   Docker Image: Stored in the container registry.

## See Also

*   GitHub Actions Workflow: `@.github/workflows/ci.yaml` 