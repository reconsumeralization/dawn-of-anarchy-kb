"""
Test script that creates differently configured FastAPI apps for testing.

This helps identify which component is causing issues.
"""

import logging
import argparse
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import uvicorn

from src.exceptions.api_exceptions import APIException


def create_basic_app():
    """Create a basic FastAPI app with just endpoints."""
    app = FastAPI(
        title="Multi-Tenant SaaS API",
        description="Basic API Test",
        version="0.1.0",
    )

    @app.get("/")
    async def root():
        """Root endpoint that returns a welcome message."""
        return {"message": "Welcome to the Multi-Tenant SaaS API"}

    @app.get("/health")
    async def health():
        """Basic health check endpoint."""
        return {"status": "ok", "version": "0.1.0"}

    return app


def create_app_with_exception_handler():
    """Create a FastAPI app with custom exception handling."""
    app = create_basic_app()

    @app.exception_handler(APIException)
    async def api_exception_handler(request: Request, exc: APIException):
        """Global exception handler for all APIException types."""
        return JSONResponse(status_code=exc.status_code, content=exc.to_error_response(), headers=exc.headers)

    return app


def create_app_with_tenant_middleware():
    """Create a FastAPI app with tenant middleware."""
    from src.middleware.tenant_resolver import TenantResolverMiddleware

    app = create_app_with_exception_handler()
    app.add_middleware(TenantResolverMiddleware)

    return app


def create_app_with_rate_limiter():
    """Create a FastAPI app with rate limiting middleware."""
    from src.middleware.rate_limiter import limiter, RateLimitExceeded, rate_limit_exceeded_handler
    from slowapi.middleware import SlowAPIMiddleware

    app = create_app_with_exception_handler()

    # Configure limiter and add rate limit exceeded handler
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

    # Add middleware after configuring limiter
    app.add_middleware(SlowAPIMiddleware)

    return app


def create_app_with_all_middleware():
    """Create a FastAPI app with all middleware."""
    from src.middleware.request_logging import RequestLoggingMiddleware
    from src.middleware.security_headers import SecurityHeadersMiddleware
    from src.middleware.tenant_resolver import TenantResolverMiddleware
    from src.middleware.rate_limiter import limiter, RateLimitExceeded, rate_limit_exceeded_handler
    from slowapi.middleware import SlowAPIMiddleware

    app = create_app_with_exception_handler()

    # Configure limiter and add rate limit exceeded handler
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

    # Add middleware (order matters)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(TenantResolverMiddleware)

    return app


def main():
    """Run the test application with selected configuration."""
    parser = argparse.ArgumentParser(description="Test different FastAPI configurations")
    parser.add_argument(
        "--level",
        choices=["basic", "exceptions", "tenant", "rate_limiter", "all"],
        default="basic",
        help="Level of middleware to include",
    )
    parser.add_argument("--port", type=int, default=8000, help="Port to run on")
    args = parser.parse_args()

    # Configure logging
    logging.basicConfig(level=logging.DEBUG)

    # Create app based on selected level
    if args.level == "basic":
        app = create_basic_app()
    elif args.level == "exceptions":
        app = create_app_with_exception_handler()
    elif args.level == "tenant":
        app = create_app_with_tenant_middleware()
    elif args.level == "rate_limiter":
        app = create_app_with_rate_limiter()
    elif args.level == "all":
        app = create_app_with_all_middleware()

    print(f"Starting app with level: {args.level} on port {args.port}")

    # Run the app
    uvicorn.run(app, host="0.0.0.0", port=args.port, log_level="debug")


if __name__ == "__main__":
    main()
