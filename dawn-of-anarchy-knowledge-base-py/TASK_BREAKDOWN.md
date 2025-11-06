# Task Breakdown, Execution Prompts & Advanced Expansion

This living document details the comprehensive, sequential sub-tasks for building and scaling the Dawn of Anarchy Knowledge Base (Python/Flask), including advanced prompts and enhancement suggestions for the Cursor AI agent and future contributors. It is designed for rapid, iterative, and collaborative development.

---

## Phase 3: Content Generation, Structuring & Enrichment (MCP-Driven)

*(Prerequisite: Phases 1 & 2 - Project Setup, Template Foundation)*

### Step 3.1: Deep Research – Product API (GraphQL) via MCP

*   **Goal:** Leverage `Dawn of Anarchy-dev-mcp` to extract and document all relevant data for the Product GraphQL API page.
*   **Sub-task 3.1.1:** Introspect Product Type Schema
    *   **Prompt:**  
        > "Using Dawn of Anarchy-dev-mcp, introspect the Admin GraphQL schema for the 'Product' type. List all primary fields (name, type, description). Format output as a markdown table for clarity."
*   **Sub-task 3.1.2:** Find Example Product Query
    *   **Prompt:**  
        > "Using Dawn of Anarchy-dev-mcp, search the docs for a simple example query to fetch a product's title and ID using the Admin GraphQL API. Provide only the GraphQL query string."
*   **Sub-task 3.1.3:** (Optional) Gather Mutation Example
    *   **Prompt:**  
        > "Find a basic mutation example for updating a product's title via the Admin GraphQL API. Provide the mutation string and a brief explanation."

### Step 3.2: Structure & Enrich GraphQL Product Data

*   **Goal:** Create and enhance `data/admin_graphql_product.json` with structured, developer-friendly content.
*   **Sub-task 3.2.1:** Generate JSON Content String
    *   **Prompt:**  
        > "Using the results from sub-tasks 3.1.1 (Product fields), 3.1.2 (example query), and optionally 3.1.3 (mutation), generate the complete JSON content for 'data/admin_graphql_product.json'.  
        > Structure:  
        > - 'title' (string, e.g., 'Product (Admin GraphQL)')  
        > - 'description' (string, concise overview)  
        > - 'fields' (array of objects: 'name', 'type', 'description')  
        > - 'query_example' (string)  
        > - 'mutation_example' (string, optional)  
        > Ensure the output is a single, valid JSON object string."
*   **Sub-task 3.2.2:** Write JSON to File
    *   **Prompt:**  
        > "Create the file 'dawn-of-anarchy-knowledge-base-py/data/admin_graphql_product.json' and write the following JSON content into it: [Insert JSON string from 3.2.1 here]"

### Step 3.3: Deep Research – Product API (REST) via MCP

*   **Goal:** Use `Dawn of Anarchy-dev-mcp` to gather and document all necessary data for the REST Product API page.
*   **Sub-task 3.3.1:** Find REST Endpoint & Fields
    *   **Prompt:**  
        > "Using Dawn of Anarchy-dev-mcp, search the docs for the Admin REST API reference for the 'Product' resource. Identify the endpoint URL pattern for retrieving a single product. List 5-7 key fields in the JSON response body, including their data type and a short description if available."
*   **Sub-task 3.3.2:** Find Example REST Response
    *   **Prompt:**  
        > "Using Dawn of Anarchy-dev-mcp, search the docs for an example JSON response body when retrieving a single product via the Admin REST API. Provide the JSON response content."
*   **Sub-task 3.3.3:** (Optional) Find Example POST/PUT Request
    *   **Prompt:**  
        > "Find an example of a POST or PUT request to create or update a product via the Admin REST API. Include the endpoint, required headers, and a sample request body."

### Step 3.4: Structure & Enrich REST Product Data

*   **Goal:** Create and enhance `data/admin_rest_product.json` with comprehensive, well-structured content.
*   **Sub-task 3.4.1:** Generate JSON Content String
    *   **Prompt:**  
        > "Using the results from sub-tasks 3.3.1 (endpoint, fields), 3.3.2 (example response), and optionally 3.3.3 (request example), generate the complete JSON content for 'data/admin_rest_product.json'.  
        > Structure:  
        > - 'title' (string)  
        > - 'description' (string)  
        > - 'endpoint' (string)  
        > - 'response_fields' (array: 'name', 'type', 'description')  
        > - 'response_example' (string)  
        > - 'request_example' (string, optional)  
        > Ensure valid JSON format."
*   **Sub-task 3.4.2:** Write JSON to File
    *   **Prompt:**  
        > "Create the file 'dawn-of-anarchy-knowledge-base-py/data/admin_rest_product.json' and write the following JSON content into it: [Insert JSON string from 3.4.1 here]"

---

## Phase 4: Flask Routing, Rendering & API Integration

*(Prerequisite: Phase 3 - Content data files created and validated)*

### Step 4.1: Implement & Enhance Flask Routes for Product Pages

*   **Goal:** Add robust, maintainable routes in `app.py` to load JSON data and render detail pages.
*   **Sub-task 4.1.1:** Add/Verify Imports
    *   **Prompt:**  
        > "In 'dawn-of-anarchy-knowledge-base-py/app.py', ensure the following imports are present at the top: 'render_template' from 'flask', and 'json', 'os'."
*   **Sub-task 4.1.2:** Implement GraphQL Product Route
    *   **Prompt:**  
        > "In 'dawn-of-anarchy-knowledge-base-py/app.py', add a Flask route for '/admin-graphql/product'. The function should:  
        > 1. Construct the path to 'data/admin_graphql_product.json' (use 'os.path.join').  
        > 2. Open and load the JSON data.  
        > 3. Handle FileNotFoundError gracefully (return 404 or error page).  
        > 4. Render 'templates/detail_page.html', passing the loaded data dictionary as context variables (unpack with **data)."
*   **Sub-task 4.1.3:** Implement REST Product Route
    *   **Prompt:**  
        > "In 'dawn-of-anarchy-knowledge-base-py/app.py', add a Flask route for '/admin-rest/product'. This function should mirror 4.1.2, but load from 'data/admin_rest_product.json'."
*   **Sub-task 4.1.4:** (Optional) Add Error Logging & User Feedback
    *   **Prompt:**  
        > "Enhance error handling in these routes to log missing file errors and display a user-friendly message if the data file is not found."

### Step 4.2: Refine & Expand Detail Template Rendering

*   **Goal:** Ensure the Jinja2 template renders all data types (tables, code blocks, etc.) cleanly and accessibly.
*   **Sub-task 4.2.1:** Verify Table Rendering Logic
    *   **Prompt:**  
        > "Review 'dawn-of-anarchy-knowledge-base-py/templates/detail_page.html'. Ensure Jinja2 loops in 'parameters' and 'fields' sections iterate over the correct list of objects (e.g., `{% for field in fields %}`) and access keys (`field.name`, `field.type`, `field.description`) for table rows."
*   **Sub-task 4.2.2:** Verify Code Block Rendering Logic
    *   **Prompt:**  
        > "Check that 'request_example', 'query_example', and 'response_example' sections display the corresponding context variable within a `<pre><code>` structure, preserving formatting."
*   **Sub-task 4.2.3:** Add Syntax Highlighting (Recommended)
    *   **Prompt:**  
        > "Integrate Prism.js for client-side syntax highlighting in 'templates/detail_page.html'.  
        > - Add Prism.js CSS and JS CDN links to 'templates/base.html'.  
        > - Use appropriate language classes (e.g., `<pre><code class='language-graphql'>` or `language-json`).  
        > - Optionally, add a toggle for light/dark code themes."
*   **Sub-task 4.2.4:** (Optional) Add Copy-to-Clipboard Buttons
    *   **Prompt:**  
        > "Enhance code blocks with a copy-to-clipboard button for user convenience."

---

## Phase 5: Testing, Validation & Iterative Improvement

*(Prerequisite: All previous phases complete for at least one resource type)*

### Step 5.1: Automated & Manual Testing

*   **Goal:** Ensure all routes, templates, and data files work as expected.
*   **Sub-task 5.1.1:** Test All Product Routes
    *   **Prompt:**  
        > "Test '/admin-graphql/product' and '/admin-rest/product' in the browser. Verify correct rendering, error handling, and mobile responsiveness."
*   **Sub-task 5.1.2:** Validate JSON Data Files
    *   **Prompt:**  
        > "Check that all JSON files in 'data/' are valid, complete, and match the expected schema."
*   **Sub-task 5.1.3:** (Optional) Add Unit Tests
    *   **Prompt:**  
        > "Add unit tests for route handlers to ensure correct file loading and error handling."

---

## Phase 6: Onboarding, User Experience & Advanced Enhancements

*(Prerequisite: Core content and routing phases complete)*

### Step 6.1: Implement Static Onboarding Guide

*   **Goal:** Add a clear, visually distinct introductory section to the main content area.
*   **Sub-task 6.1.1:** Add Intro Text to Base Template
    *   **Prompt:**  
        > "In 'templates/base.html', within the main content div (class 'ml-64'), add a small, styled introductory section just before the '{% block content %}' tag. Briefly explain the sidebar navigation and main content area. Use Tailwind CSS for a subtle, modern look (e.g., bg-blue-50 dark:bg-gray-800, p-3, rounded-lg, text-sm)."

### Step 6.2: (Future) Implement Interactive Tour

*   **Goal:** Integrate a JavaScript library (e.g., Shepherd.js) for a step-by-step guided tour.
*   **Sub-task 6.2.1:** Choose & Install Library
*   **Sub-task 6.2.2:** Define Tour Steps
*   **Sub-task 6.2.3:** Integrate Tour Logic

### Step 6.3: (Optional) Add User Feedback & Analytics

*   **Goal:** Collect user feedback and usage analytics for continuous improvement.
*   **Sub-task 6.3.1:** Add Feedback Widget
    *   **Prompt:**  
        > "Integrate a simple feedback form or widget on detail pages for users to report issues or suggest improvements."
*   **Sub-task 6.3.2:** Integrate Analytics
    *   **Prompt:**  
        > "Add privacy-respecting analytics (e.g., Plausible, Fathom) to track page views and engagement."

---

## Phase 7+: Continuous Expansion

- Add new resource types (e.g., Orders, Customers) following the same pattern.
- Expand documentation coverage (webhooks, metafields, custom apps, etc.).
- Iterate on UI/UX based on user feedback and analytics.
- Automate content generation and validation where possible.

---

*This document is continuously evolving. For every new resource or feature, follow the established pattern: research → structure data → implement route → render template → test → enhance UX.  
reviews, test, and verify the implementation using Rapid Paced Development where you ALWAYS make a LOT of content and iterate on it!*