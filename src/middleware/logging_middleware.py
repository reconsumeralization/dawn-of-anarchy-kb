"""
Middleware for request logging with correlation ID tracking.

This middleware logs all requests and responses with timing information,
and propagates correlation IDs for distributed tracing.
"""
import time
import uuid
from typing import Optional, Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

# Get a logger for this middleware
logger = structlog.get_logger("api.request")

# Headers for correlation ID tracking
CORRELATION_ID_HEADER = "x-correlation-id"
REQUEST_ID_HEADER = "x-request-id"


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for logging request/response details and managing correlation IDs.
    
    Features:
    - Logs request start and completion
    - Tracks request timing
    - Propagates correlation IDs for distributed tracing
    - Captures client details, path, and method
    - Records response status and timing
    - Handles exceptions and logs errors
    
    Usage:
    Add to your FastAPI app:
    ```
    app.add_middleware(RequestLoggingMiddleware)
    ```
    """
    
    def __init__(
        self, 
        app: ASGIApp,
        correlation_id_header: str = CORRELATION_ID_HEADER,
        request_id_header: str = REQUEST_ID_HEADER,
        exclude_paths: Optional[list] = None,
        log_request_headers: bool = False,
    ):
        super().__init__(app)
        self.correlation_id_header = correlation_id_header
        self.request_id_header = request_id_header
        self.exclude_paths = exclude_paths or ["/health", "/metrics"]
        self.log_request_headers = log_request_headers

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Skip logging for excluded paths
        if any(request.url.path.startswith(path) for path in self.exclude_paths):
            return await call_next(request)
            
        # Get or generate correlation and request IDs
        correlation_id = self._get_correlation_id(request)
        request_id = self._get_request_id(request)
        
        # Start timing
        start_time = time.perf_counter()
        
        # Bind correlation info to all log messages in this context
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            correlation_id=correlation_id,
            request_id=request_id,
            path=request.url.path,
            method=request.method,
            query_params=str(request.query_params) if request.query_params else None,
            client_host=request.client.host if request.client else None,
            client_port=request.client.port if request.client else None,
        )
        
        # Log headers if enabled (careful with sensitive data)
        if self.log_request_headers:
            structlog.contextvars.bind_contextvars(
                headers={k: v for k, v in request.headers.items() 
                        if k.lower() not in ('authorization', 'cookie')}
            )
        
        logger.info("Request started")
        
        response = None
        try:
            # Process the request
            response = await call_next(request)
            
            # Add correlation IDs to response headers
            response.headers[self.correlation_id_header] = correlation_id
            response.headers[self.request_id_header] = request_id
            
            # Calculate timing
            process_time = time.perf_counter() - start_time
            
            # Log response info
            structlog.contextvars.bind_contextvars(
                status_code=response.status_code,
                process_time_ms=round(process_time * 1000, 2)
            )
            
            if 400 <= response.status_code < 500:
                logger.warning("Request completed with client error")
            elif response.status_code >= 500:
                logger.error("Request completed with server error")
            else:
                logger.info("Request completed successfully")
                
        except Exception as e:
            # Log unhandled exceptions
            process_time = time.perf_counter() - start_time
            structlog.contextvars.bind_contextvars(
                status_code=500,  # Assume 500 for unhandled exceptions
                process_time_ms=round(process_time * 1000, 2),
                error=str(e),
                error_type=e.__class__.__name__,
            )
            logger.exception("Request failed with unhandled exception")
            raise  # Re-raise to let FastAPI handle the exception
        finally:
            # Always clear context vars after request
            structlog.contextvars.clear_contextvars()
            
        return response
    
    def _get_correlation_id(self, request: Request) -> str:
        """Get existing correlation ID from header or generate a new one."""
        return request.headers.get(self.correlation_id_header, str(uuid.uuid4()))
    
    def _get_request_id(self, request: Request) -> str:
        """Get existing request ID from header or generate a new one.""" 
        return request.headers.get(self.request_id_header, str(uuid.uuid4()))


# Factory function for easier middleware initialization with custom settings
def create_logging_middleware(
    exclude_paths: Optional[list] = None,
    log_request_headers: bool = False,
    correlation_id_header: str = CORRELATION_ID_HEADER,
    request_id_header: str = REQUEST_ID_HEADER,
) -> Callable[[ASGIApp], RequestLoggingMiddleware]:
    """
    Create a factory for the RequestLoggingMiddleware with custom settings.
    
    Usage:
    ```
    app.add_middleware(
        create_logging_middleware(
            exclude_paths=["/health", "/docs"],
            log_request_headers=True
        )
    )
    ```
    """
    def _create_middleware(app: ASGIApp) -> RequestLoggingMiddleware:
        return RequestLoggingMiddleware(
            app=app,
            exclude_paths=exclude_paths,
            log_request_headers=log_request_headers,
            correlation_id_header=correlation_id_header,
            request_id_header=request_id_header,
        )
    return _create_middleware 