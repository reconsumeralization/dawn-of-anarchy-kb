# Project Directory Structure

This document outlines the main top-level directories in the project and their purpose.

```
/
├── .github/            # GitHub Actions workflows (CI/CD)
├── config/             # Application configuration (settings models)
├── data/               # Example data, fixed data sets (if any)
├── database/           # Database related files (Alembic migrations, schemas)
├── documentation/      # Project documentation (markdown files)
├── infrastructure/     # Infrastructure as Code (Terraform)
├── locales/            # Localization files (Gettext)
├── monitoring/         # (Placeholder) Monitoring configurations (dashboards, alerts)
├── scripts/            # Utility & operational scripts
├── src/                # Core application source code (FastAPI app, models, logic)
├── static/             # Static files served directly (e.g., CSS, JS for internal tools/docs)
├── templates/          # Templates (e.g., HTML for emails, internal UI)
├── tests/              # Unit, integration, and end-to-end tests
├── tools/              # Developer tooling (e.g., CLI)
├── .dockerignore       # Files ignored by Docker builds
├── .env.example        # Example environment variables file
├── .flake8             # Flake8 configuration
├── .gitignore          # Files ignored by Git
├── CONTRIBUTING.md     # Guidelines for contributors
├── Dockerfile          # Defines the production Docker image
├── LICENSE             # (TODO) Project license file
├── README.md           # Main project entry point and overview
├── main.py             # FastAPI application entry point
├── pyproject.toml      # Python project metadata, tool configurations (black, isort)
├── requirements-dev.txt # Development/test dependencies
└── requirements.txt    # Core application dependencies
```

## Top-Level Directory Purposes

*   **`.github/`**: Contains CI/CD workflow definitions for GitHub Actions.
*   **`config/`**: Holds application configuration logic, primarily Pydantic settings models loading from environment variables or `.env` files.
*   **`data/`**: Stores static data files, example payloads, or data used for seeding/testing.
*   **`database/`**: Manages database concerns, including schema definitions (SQL DDL) and Alembic migration scripts.
*   **`documentation/`**: Contains all project documentation written in Markdown, organized by topic (architecture, features, ops, api, etc.).
*   **`infrastructure/`**: Houses Infrastructure as Code (IaC) definitions, currently using Terraform.
*   **`locales/`**: Stores localization files (e.g., `.po`, `.mo`) used by Gettext for internationalization.
*   **`monitoring/`**: (Placeholder) Intended for storing monitoring configurations like dashboards (e.g., Grafana JSON) or alert rules (e.g., Prometheus rules).
*   **`scripts/`**: Contains helper scripts for various tasks like linting, security checks, data seeding, SDK generation, etc.
*   **`src/`**: The heart of the application; contains all core Python source code including FastAPI endpoints, middleware, data models, business logic, utility libraries, etc.
*   **`static/`**: Holds static assets (CSS, JavaScript, images) that might be served directly by the application (e.g., for built-in docs or simple internal UIs).
*   **`templates/`**: Contains template files (e.g., Jinja2 templates) used for generating HTML (like emails) or other text-based formats.
*   **`tests/`**: Includes all automated tests, typically separated into `unit/` and `api/` (integration) subdirectories.
*   **`tools/`**: Contains developer-facing tools built as part of the project, such as the command-line interface (CLI). 