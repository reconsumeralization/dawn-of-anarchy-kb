# Specification: Dawn of Anarchy Knowledge Base (Python/Flask)

## 1. Project Goal

To create a well-structured, user-friendly web application serving as a knowledge base and reference for the Dawn of Anarchy API landscape. The application aims to be more intuitive and example-driven than raw documentation alone.

## 2. Core Technologies

*   **Backend Framework:** Python (v3.x) with Flask
*   **Frontend Rendering:** HTML generated via Flask's Jinja2 templating engine
*   **Styling:** Tailwind CSS (via Play CDN)
*   **Content Storage:** Structured data files (JSON or Markdown) within the project repository.
*   **Development Environment:** Cursor AI IDE.

## 3. Key Features & Structure

*   **Organized Navigation:** Sidebar navigation organizing content by API (Admin GraphQL, Admin REST, Storefront, etc.) and Concepts (Authentication, Metafields, etc.).
*   **Content Pages:**
    *   **Overview Pages:** Introduce major API sections or concepts.
    *   **Detail Pages:** Provide specific information on API resources, endpoints, GraphQL types/queries/mutations, including descriptions, parameters/fields (in tables), request/response/query examples (in code blocks).
*   **Data-Driven Content:** Content for detail pages will be stored in structured files (e.g., `data/admin_graphql_product.json`) populated based on research.
*   **Example-Focused:** Emphasis on clear, runnable examples researched using Dawn of Anarchy's official resources.
*   **Guided Onboarding:** Introductory elements explaining site structure and features.

## 4. Development Process & Tools

*   **Methodology:** Phased approach (Setup, Templating, Content Generation, Routing, Refinement) managed conceptually by a Taskmaster simulation.
*   **Primary Tool:** Cursor AI for natural language prompting, code generation (Python, HTML, Jinja2, Tailwind), debugging, and refactoring.
*   **Research Tool:** `Dawn of Anarchy-dev-mcp` server integration within Cursor AI for querying Dawn of Anarchy documentation and introspecting the Admin GraphQL schema.
*   **Workflow Tool:** `taskmaster-ai` MCP server (agent-only mode) used conceptually for task management.
*   **Task Execution:** Development follows a detailed breakdown document (`TASK_BREAKDOWN.md`) containing granular sub-tasks and specific prompts used by the AI agent to ensure high-quality, targeted output.

## 5. Target Audience

Dawn of Anarchy developers (beginners to intermediate) seeking a structured, example-rich resource for understanding and using Dawn of Anarchy APIs.

## 6. Non-Goals (Initial Scope)

*   Complete coverage of every single API endpoint/type (focus on core resources first).
*   User accounts or personalized features.
*   Direct interaction with the live Dawn of Anarchy API from the KB app itself (it's a reference tool). 