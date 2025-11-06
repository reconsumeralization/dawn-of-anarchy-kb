"""
Main FastAPI application entry point.
"""

import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import uvicorn

# Import settings
from config.settings import settings

# Import logging configuration
from src.lib.logging_config import configure_logging

# Import middleware and exception handlers
from slowapi.middleware import SlowAPIMiddleware
from src.middleware.tenant_resolver import TenantResolverMiddleware
from src.middleware.rate_limiter import limiter, RateLimitExceeded, rate_limit_exceeded_handler
from src.middleware.security_headers import SecurityHeadersMiddleware
from src.exceptions.api_exceptions import APIException

# Import routers
from src.endpoints import health, products

# Configure logging
configure_logging()
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Multi-Tenant SaaS API",
    description="API for the Multi-Tenant SaaS platform.",
    version=settings.app.version,
)


# Add exception handlers
@app.exception_handler(APIException)
async def api_exception_handler(request: Request, exc: APIException):
    """Global exception handler for all APIException types."""
    return JSONResponse(status_code=exc.status_code, content=exc.to_error_response(), headers=exc.headers)


# Configure limiter and add rate limit exceeded handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# Add middleware in correct order (ordering matters)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(SlowAPIMiddleware)  # Add rate limiting before tenant resolution
app.add_middleware(TenantResolverMiddleware)

# Include routers
app.include_router(health.router)
app.include_router(products.router)


@app.get("/")
async def root():
    """Root endpoint that returns a welcome message."""
    return {"message": "Welcome to the Multi-Tenant SaaS API"}


if __name__ == "__main__":
    # Run the app
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True, log_level="debug")
