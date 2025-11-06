"""
Rate limiting middleware using slowapi.
"""

import logging
from typing import Union, Any
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from starlette.requests import Request
from starlette.responses import JSONResponse

from config.settings import settings

# Set up logging for this module
logger = logging.getLogger(__name__)


def get_limiter_key(request: Request) -> str:
    """
    Determines the key for rate limiting.
    Tries to use tenant ID or user ID if available in request state,
    otherwise falls back to IP address.

    Requires other middleware (e.g., TenantResolver, AuthN) to populate
    `request.state.tenant_id` or `request.state.user_id`.
    """
    try:
        tenant_id = getattr(request.state, "tenant_id", None)
        user_id = getattr(request.state, "user_id", None)

        if user_id:
            # Limit per user (potentially across tenants if user ID is globally unique)
            # If user ID is tenant-specific, prefix with tenant ID
            prefix = f"tenant_{tenant_id}_" if tenant_id else ""
            key = f"{prefix}user:{user_id}"
            logger.debug(f"Rate limiting key by user: {key}")
            return key
        elif tenant_id:
            # Limit per tenant (if user is not identified)
            key = f"tenant:{tenant_id}"
            logger.debug(f"Rate limiting key by tenant: {key}")
            return key
        else:
            # Fallback to IP address if no tenant or user identified
            key = get_remote_address(request)
            logger.debug(f"Rate limiting key by IP: {key}")
            return key
    except Exception as e:
        # If anything goes wrong, fall back to IP address
        logger.error(f"Error in rate limiter key function: {str(e)}")
        return get_remote_address(request)


# Convert default limit from int to string with "/minute" suffix if needed
default_limits = settings.rate_limit.default_limit
if isinstance(default_limits, int):
    default_limits = f"{default_limits}/minute"

# Initialize the limiter with simple memory backend for testing
limiter = Limiter(
    key_func=get_limiter_key,  # Use our custom key function
    default_limits=[default_limits],  # Use limit from settings
    storage_uri="memory://",
    storage_options={},
    strategy="fixed-window",
    enabled=True,
)


# Create our own rate limit exceeded handler
async def rate_limit_exceeded_handler(request: Request, exc: Any) -> JSONResponse:
    """
    Handler for rate limit exceeded errors.
    Returns a JSON response with a 429 status code.
    
    This handler is designed to work with any exception type, even if it doesn't have
    a 'detail' attribute, making it more robust.
    """
    # Extract error message safely
    error_msg = "Rate limit exceeded: Too many requests"
    
    try:
        if hasattr(exc, "detail"):
            error_msg = f"Rate limit exceeded: {exc.detail}"
        elif hasattr(exc, "__str__"):
            error_msg = f"Rate limit exceeded: {str(exc)}"
    except Exception as e:
        logger.error(f"Error in rate limit exceeded handler: {str(e)}")
    
    return JSONResponse(
        status_code=429,
        content={"error": error_msg},
        headers={"Retry-After": "60"},  # Suggest client retry after 1 minute
    )


# Re-export for convenience
RateLimitExceeded = RateLimitExceeded

# The middleware needs to be added to the app separately
# Example usage in an endpoint:
# from fastapi import APIRouter, Depends
# from ..middleware.rate_limiter import limiter
#
# router = APIRouter()
#
# @router.get("/limited")
# @limiter.limit("5/minute") # Override default limit for this specific endpoint
# async def limited_route():
#     return {"message": "This endpoint is rate limited"}
