# Observability

This document outlines the observability features implemented in the Multi-Tenant SaaS API, focusing primarily on logging.

## Structured Logging

The application utilizes the `structlog` library to produce structured logs in JSON format. This provides a consistent and machine-parseable output suitable for log aggregation and analysis platforms (e.g., ELK stack, Datadog, Splunk).

### Configuration

Logging is configured centrally in `@src/lib/logging_config.py`. Key features of the configuration include:

*   **JSON Output:** Logs are rendered as JSON objects.
*   **Standard Fields:** Each log record automatically includes:
    *   `timestamp`: ISO 8601 formatted timestamp.
    *   `log_level`: (e.g., "info", "warning", "error").
    *   `logger`: The name of the logger instance (usually the module path).
    *   `message`: The main log message (renamed from `event`).
*   **Context Variables:** `structlog.contextvars` are used to enrich logs with context-specific information, especially within request handling.
*   **Level Control:** The minimum log level is controlled by the `LOG_LEVEL` environment variable (defaulting to `INFO`).

### Example Log Record

```json
{
  "timestamp": "2023-10-27T10:30:00.123456Z",
  "log_level": "info",
  "logger": "src.middleware.request_logging",
  "message": "Request finished",
  "path": "/health",
  "method": "GET",
  "client_host": "127.0.0.1",
  "client_port": 54321,
  "request_id": "abc-123", // If provided in request header
  "status_code": 200,
  "process_time_ms": 5.72
}
```

## Request Logging

A custom middleware, `RequestLoggingMiddleware` (defined in `@src/middleware/request_logging.py`), is implemented to automatically log details for every incoming HTTP request.

### Functionality

1.  **Start Log:** When a request is received, a log entry with `message: "Request started"` is generated, including basic request details (`method`, `path`, `client_host`, `client_port`, `request_id`).
2.  **End Log:** After the request has been processed (successfully or with an error), a log entry with `message: "Request finished"` (or `"Request failed..."`) is generated.
3.  **Context Enrichment:** This final log includes:
    *   All details from the start log.
    *   `status_code`: The HTTP status code of the response.
    *   `process_time_ms`: The total time taken to process the request in milliseconds.
    *   `exception` (Optional): If an unhandled exception occurred during processing, the exception string is logged, and the log level is set to `error`.

This middleware is added early in the application setup (`main.py`) to ensure it captures the timing accurately for the entire request lifecycle, including other middleware processing.

## Metrics and Tracing (Future)

While not yet implemented, the plan includes:

*   **Metrics:** Integrating Prometheus or a similar system to expose application metrics (e.g., request counts, error rates, latency histograms) via an endpoint (e.g., `/metrics`).
*   **Distributed Tracing:** Implementing OpenTelemetry or a similar standard to trace requests across different services (if applicable in the future) and within the application itself (e.g., database query timing, external API call latency). 