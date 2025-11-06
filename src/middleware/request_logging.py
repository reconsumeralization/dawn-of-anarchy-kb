"""
Request logging middleware for tracking API requests and responses.

This middleware logs information about incoming requests and the corresponding responses,
including timing information, status codes, and optionally request/response bodies.
"""
import time
from typing import Optional

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from config.settings import settings

logger = structlog.get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for logging request and response information.
    
    Logs all incoming requests with useful information such as method, path,
    status code, and timing data. Can optionally log request and response
    bodies for debugging purposes (controlled by settings).
    """
    
    def __init__(self, app: ASGIApp):
        """Initialize the middleware."""
        super().__init__(app)
    
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """
        Process a request and log information about it.
        
        Args:
            request: The incoming request
            call_next: Function to call the next middleware or endpoint
            
        Returns:
            The response from downstream handlers
        """
        # Extract request information for logging
        request_id = self._get_or_generate_request_id(request)
        start_time = time.time()
        
        # Prepare structured log context
        request_log = {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "client": self._get_client_info(request),
        }
        
        # Add request_id to headers for correlation across logs
        request.headers.__dict__["_list"].append(
            (b"x-request-id", str(request_id).encode())
        )
        
        # Begin request log entry
        logger.info(
            "Request received",
            **request_log
        )
        
        # Log request body if enabled
        if settings.logging.log_request_body:
            try:
                body = await self._get_request_body(request)
                if body:
                    logger.debug("Request body", body=body, **request_log)
            except Exception as e:
                logger.warning("Failed to log request body", error=str(e), **request_log)
        
        # Process the request
        try:
            response = await call_next(request)
            
            # Calculate timing
            process_time = time.time() - start_time
            
            # Add response information to log
            request_log.update({
                "status_code": response.status_code,
                "processing_time": round(process_time * 1000, 2),  # in ms
            })
            
            # Log response body if enabled for non-binary responses
            if (
                settings.logging.log_response_body
                and response.status_code != 204  # No Content
                and "application/json" in response.headers.get("content-type", "")
            ):
                try:
                    response_body = await self._get_response_body(response)
                    if response_body:
                        logger.debug("Response body", body=response_body, **request_log)
                except Exception as e:
                    logger.warning("Failed to log response body", error=str(e), **request_log)
            
            # Add request_id to response headers for correlation
            response.headers["X-Request-ID"] = str(request_id)
            
            # Complete request log
            logger.info(
                "Request completed",
                **request_log
            )
            
            return response
        except Exception as e:
            # Log exceptions
            process_time = time.time() - start_time
            logger.exception(
                "Request failed",
                error=str(e),
                processing_time=round(process_time * 1000, 2),
                **request_log
            )
            raise
    
    def _get_or_generate_request_id(self, request: Request) -> str:
        """
        Get an existing request ID from headers or generate a new one.
        
        Args:
            request: The incoming request
            
        Returns:
            A request ID string
        """
        import uuid
        
        # Check for existing request ID in headers
        for header in ["x-request-id", "x-correlation-id"]:
            request_id = request.headers.get(header)
            if request_id:
                return request_id
        
        # Generate a new request ID
        return str(uuid.uuid4())
    
    def _get_client_info(self, request: Request) -> str:
        """
        Get client information from the request.
        
        Args:
            request: The incoming request
            
        Returns:
            A string with client IP address and other relevant info
        """
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        
        client = request.client
        if client:
            return f"{client.host}:{client.port}"
        
        return "unknown"
    
    async def _get_request_body(self, request: Request) -> Optional[str]:
        """
        Get the request body if possible.
        
        Args:
            request: The incoming request
            
        Returns:
            The request body as a string, or None if it can't be read
        """
        if request.method in ["GET", "DELETE"]:
            return None
            
        try:
            body = await request.body()
            # Reset request body position
            await request._receive()
            return body.decode("utf-8")
        except Exception:
            return None
    
    async def _get_response_body(self, response: Response) -> Optional[str]:
        """
        Get the response body if possible.
        
        Args:
            response: The outgoing response
            
        Returns:
            The response body as a string, or None if it can't be read
        """
        try:
            body = response.body
            if body:
                return body.decode("utf-8")
            return None
        except Exception:
            return None 