# API Error Handling Strategy

This document outlines the standard approach for handling and reporting errors within the Multi-Tenant SaaS API. Consistency in error responses is crucial for API consumers.

## Standard Error Response Format

All API errors, regardless of the HTTP status code (except for potentially 5xx errors where the server might be unable to format a response), MUST adhere to the following JSON structure:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Input validation failed.",
    "details": [
      {
        "field": "email",
        "issue": "Invalid email format."
      },
      {
        "field": "password",
        "issue": "Password must be at least 8 characters long."
      }
    ],
    "trace_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
    "timestamp": "2023-10-27T10:30:00Z"
  }
}
```

**Fields:**

*   `error.code` (String, UPPER_SNAKE_CASE): A machine-readable code identifying the specific error type. See [Error Codes](#error-codes) below.
*   `error.message` (String): A human-readable summary of the error. This message should be relatively stable and suitable for displaying to end-users in some contexts, but avoid revealing sensitive internal details.
*   `error.details` (Array<Object> | Object | String, Optional): Provides specific details about the error. The structure depends on the error type:
    *   For validation errors (`VALIDATION_ERROR`), it's typically an array of objects, each specifying the `field` and the `issue`.
    *   For other errors, it might be a simple string or a structured object containing relevant context (e.g., resource ID for `NOT_FOUND`). This field should generally *not* contain stack traces or overly sensitive information.
*   `error.trace_id` (String, UUID): A unique identifier for this specific request instance. This ID MUST be logged alongside the error details on the server-side, enabling correlation between the client-reported error and server logs for debugging. Generate this ID early in the request lifecycle (e.g., in middleware).
*   `error.timestamp` (String, ISO 8601): The UTC timestamp when the error occurred.

## Error Codes and HTTP Status Mapping

The following table maps standard error types to their corresponding `code` and default HTTP Status Code:

| Error Type             | `code`                  | HTTP Status | Description                                                                 | Details Example (`error.details`)                               |
| :--------------------- | :---------------------- | :---------- | :-------------------------------------------------------------------------- | :-------------------------------------------------------------- |
| Input Validation       | `VALIDATION_ERROR`      | 400         | Request data failed validation rules (e.g., missing fields, invalid format). | `[{"field": "name", "issue": "Value is required"}]`             |
| Authentication Required | `AUTHENTICATION_FAILED` | 401         | Valid authentication credentials were not provided or are invalid.        | `"Authentication credentials were not provided."`                 |
| Authorization Denied   | `AUTHORIZATION_FAILED`  | 403         | Authenticated user lacks permission to perform the requested action.        | `"User does not have permission to access this resource."`        |
| Resource Not Found     | `NOT_FOUND`             | 404         | The requested resource (e.g., product, user, tenant) does not exist.        | `{"resource_type": "Product", "resource_id": "prod_123"}`        |
| Method Not Allowed     | `METHOD_NOT_ALLOWED`    | 405         | The HTTP method used is not supported for the requested resource.         | `"HTTP method 'PUT' not allowed for this endpoint."`             |
| Conflict               | `CONFLICT`              | 409         | The request could not be completed due to a conflict (e.g., duplicate unique field). | `"Resource with email 'test@example.com' already exists."`      |
| Unprocessable Entity   | `UNPROCESSABLE_ENTITY`  | 422         | The request was well-formed but contained semantic errors (often used by frameworks like FastAPI for validation). | `[{"field": "order.items", "issue": "Quantity cannot exceed stock"}]` |
| Rate Limit Exceeded    | `RATE_LIMIT_EXCEEDED`   | 429         | The user has sent too many requests in a given amount of time.            | `"Rate limit exceeded. Try again later."`                       |
| Tenant Not Found       | `TENANT_NOT_FOUND`      | 400 / 404   | The specified Tenant ID could not be resolved or does not exist. (400 if malformed ID, 404 if valid format but not found). | `"Tenant ID 'invalid-tenant' could not be resolved."`           |
| Internal Server Error  | `INTERNAL_SERVER_ERROR` | 500         | An unexpected error occurred on the server.                               | `"An unexpected error occurred. Please contact support."`       |
| Service Unavailable    | `SERVICE_UNAVAILABLE`   | 503         | The server is temporarily unable to handle the request (e.g., maintenance, overload). | `"The service is temporarily unavailable. Please try again later."` |
| Bad Gateway            | `BAD_GATEWAY`           | 502         | The server, while acting as a gateway or proxy, received an invalid response from an upstream server. | `"Upstream service returned an invalid response."`                |

**Note:** Use the most specific error code and status possible. Avoid defaulting to `INTERNAL_SERVER_ERROR` unless truly necessary.

## Error Handling Guidelines

*   **Catch Specific Exceptions:** Application code should catch specific, anticipated exceptions (e.g., `DatabaseError`, custom exceptions like `TenantNotFoundException`) and map them to the appropriate standard API error response using dedicated exception handlers (e.g., FastAPI's `@app.exception_handler`).
*   **Generic Handlers:** Implement generic handlers for base custom exceptions (e.g., `APIException`), standard Python exceptions (`Exception`), and framework exceptions (e.g., `StarletteHTTPException`, `RequestValidationError`) to ensure all errors are consistently formatted.
*   **Logging:**
    *   **All** 4xx and 5xx errors MUST be logged on the server-side.
    *   Logs MUST include the `trace_id` from the error response.
    *   Logs should contain **detailed** context, including the full request (headers, body - potentially redacted for sensitive data), user ID, tenant ID, and the **full exception traceback** (especially for 5xx errors).
    *   Use structured logging (JSON) for easier parsing and analysis.
*   **User-Facing vs. Internal Errors:**
    *   Error messages (`error.message`) returned to the client should be helpful but **avoid exposing internal implementation details**, stack traces, or sensitive information.
    *   Detailed diagnostic information belongs in server-side logs, correlated via the `trace_id`.
*   **Fail Fast:** Validate inputs (format, permissions, existence) as early as possible in the request lifecycle to provide immediate feedback.

## Custom Exceptions

Define custom exception classes inheriting from a base `APIException` to represent specific business logic or application errors. These should encapsulate the appropriate `code`, `status_code`, `message`, and optionally `details`. See `@src/exceptions/api_exceptions.py`. 