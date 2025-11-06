# Contributing Guidelines

Thank you for considering contributing to this project! Please take a moment to review these guidelines.

## Development Setup

1.  **Prerequisites:**
    *   Python (version specified in `.python-version` or `pyproject.toml`, e.g., 3.10+)
    *   Poetry (recommended for dependency management) or `pip`
    *   Docker & Docker Compose (for running dependencies like DB, Cache)
    *   Make (optional, for using Makefile commands)

2.  **Clone the repository:**
    ```bash
    git clone <repository-url>
    cd <repository-name>
    ```

3.  **Set up environment & Install dependencies:**
    *   **(Recommended: Poetry)**
        ```bash
        poetry install
        ```
    *   **(Alternative: pip)**
        ```bash
        python -m venv .venv
        source .venv/bin/activate # On Windows use `.venv\Scripts\activate`
        pip install -r requirements.txt
        pip install -r requirements-dev.txt # If you have separate dev requirements
        ```

4.  **Set up Environment Variables:**
    *   Copy `.env.example` to `.env`.
    *   Fill in the required variables in `.env` (Database URL, secrets, etc.). **Do not commit `.env`!**

5.  **Run Dependencies (Docker Compose):**
    ```bash
    docker-compose up -d # Make sure you have a docker-compose.yml defined
    ```

6.  **Run Database Migrations:**
    ```bash
    # Activate virtual environment if not already active
    alembic upgrade head
    ```

7.  **Run the Development Server:**
    ```bash
    # Activate virtual environment if not already active
    uvicorn src.main:app --reload --port 8000
    ```

## Coding Standards

*   **Formatting:** Use `black` for code formatting. Run `black .` before committing.
*   **Imports:** Use `isort` for import sorting. Run `isort .` before committing.
*   **Linting:** Use `flake8` for linting. Ensure `flake8 .` passes without errors. Configuration is in `setup.cfg` or `pyproject.toml`.
*   **Type Hinting:** Use Python type hints extensively for function signatures and variables. Check with `mypy` (if configured).

## Testing

*   Write unit tests (`@tests/unit`) for individual functions and classes.
*   Write integration/API tests (`@tests/api`) for testing API endpoints and interactions between components.
*   Use `pytest` as the test runner.
*   Run tests locally: `pytest @tests`
*   Ensure good test coverage. Check coverage with `pytest --cov=@src @tests`.

## Pull Request (PR) Process

1.  **Fork** the repository.
2.  Create a **new branch** for your feature or bug fix (`git checkout -b feature/your-feature-name` or `bugfix/issue-123`).
3.  Make your changes, adhering to coding standards and writing tests.
4.  Ensure all tests pass (`pytest @tests`).
5.  Ensure linters pass (`make lint` or run `black`, `isort`, `flake8`).
6.  Commit your changes using **Conventional Commits** format (e.g., `feat: Add user profile endpoint`, `fix: Correct calculation in order processing`, `docs: Update README setup instructions`).
7.  Push your branch to your fork (`git push origin feature/your-feature-name`).
8.  Open a **Pull Request** against the `develop` branch (or `main` if it's the primary development branch) of the original repository.
9.  Clearly describe the purpose of your PR and link to any relevant issues.
10. Ensure CI checks pass on your PR.
11. Be responsive to code review feedback.

## Commit Message Conventions

Please follow the [Conventional Commits](https://www.conventionalcommits.org/) specification. This helps in automating changelogs and understanding the commit history.

**Examples:**

*   `feat: Implement product search functionality`
*   `fix: Resolve issue with webhook signature verification`
*   `docs: Add section on multi-tenancy to architecture guide`
*   `style: Apply black formatting to auth module`
*   `refactor: Improve database query efficiency in reporting`
*   `test: Add unit tests for payment gateway abstraction`
*   `chore: Update CI configuration`

Thank you for contributing! 