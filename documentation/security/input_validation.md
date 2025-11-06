# Input Validation Strategy

This document outlines the primary strategy for handling input validation within the Multi-Tenant SaaS API.

## Core Principle: Pydantic Models

The primary mechanism for input validation relies heavily on **Pydantic models** used throughout the FastAPI application.

## How it Works

1.  **API Boundaries:** Pydantic models are defined in `@src/models/` and `@src/schemas/` and are used directly in FastAPI path operations (e.g., `@router.post`, `@router.get`) to declare:
    *   Request body structures.
    *   Query parameters.
    *   Path parameters.
    *   Request headers (less common, but possible).
2.  **Automatic Validation:** FastAPI automatically uses these Pydantic models to:
    *   **Parse:** Convert incoming JSON request bodies and other parameters into Python objects.
    *   **Validate:** Check incoming data against the type hints and validation rules defined in the Pydantic models (e.g., required fields, data types like `int`, `str`, `UUID`, `datetime`, constraints like `min_length`, `max_length`, `gt`, `lt`, custom validators).
3.  **Error Handling:** If validation fails, FastAPI automatically generates and returns a `422 Unprocessable Entity` HTTP response. This response includes detailed information about the validation errors (e.g., which field failed, the type of error, the location - body/query/path).

## Advantages

*   **Declarative:** Validation rules are declared directly within the data models, keeping validation logic close to the data structure.
*   **Automatic & Consistent:** FastAPI handles the validation process automatically and consistently across all endpoints using Pydantic.
*   **Reduced Boilerplate:** Eliminates the need for manual validation code within endpoint functions for standard type and format checks.
*   **Detailed Errors:** Provides clear and structured error messages to API clients upon validation failure.

## Scope

This strategy covers:

*   **Type Correctness:** Ensuring data types match expectations (e.g., an integer is an integer).
*   **Presence:** Ensuring required fields are present.
*   **Format:** Basic format validation (e.g., UUIDs, dates, email formats via specific Pydantic types).
*   **Value Constraints:** Simple constraints defined in models (e.g., string length, number ranges).

## Limitations & Further Considerations

*   **Complex Business Logic Validation:** Validation requiring complex cross-field checks or database lookups (e.g., checking if a referenced entity exists) is typically performed within the endpoint logic or service layer after initial Pydantic validation passes.
*   **Security Implications:** While Pydantic prevents many basic injection-style attacks by enforcing types, developers must still be cautious about how validated data is used (e.g., ensuring proper SQL parameterization even if data *looks* valid).
*   **Custom Validators:** Pydantic allows for custom validators within models for more complex, single-field validation scenarios.

**Conclusion:** The consistent use of Pydantic models at API boundaries forms the foundation of our input validation strategy, providing automatic, type-safe handling of incoming data and clear error responses. 