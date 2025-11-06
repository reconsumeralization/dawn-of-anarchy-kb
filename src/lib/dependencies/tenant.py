"""
Tenant dependency utilities.

This module provides dependencies for retrieving tenant context in FastAPI routes.
"""

from typing import Optional

import structlog
from fastapi import Depends, Request, HTTPException, status

from src.exceptions.api_exceptions import TenantNotFoundException

logger = structlog.get_logger(__name__)

async def get_tenant_id(request: Request) -> str:
    """
    FastAPI dependency to get the current tenant ID from request state.
    
    This dependency is used in API routes to ensure the tenant ID is available
    and to make it easily accessible to route handlers.
    
    Args:
        request: The FastAPI request object
        
    Returns:
        The tenant ID string
        
    Raises:
        TenantNotFoundException: If no tenant ID is available in the request state
    """
    tenant_id = getattr(request.state, "tenant_id", None)
    
    if not tenant_id:
        logger.warning("No tenant ID found in request state")
        raise TenantNotFoundException()
        
    return tenant_id

async def get_optional_tenant_id(request: Request) -> Optional[str]:
    """
    FastAPI dependency to get the tenant ID if available, without requiring it.
    
    This is useful for tenant-aware but not tenant-required routes, such as
    admin operations that could operate across tenants.
    
    Args:
        request: The FastAPI request object
        
    Returns:
        The tenant ID string if available, or None
    """
    return getattr(request.state, "tenant_id", None)

# Example usage in a route:
# @router.get("/items/")
# async def get_items(tenant_id: str = Depends(get_tenant_id)):
#     # tenant_id is guaranteed to be present
#     return {"tenant_id": tenant_id, "items": [...]}
#
# @router.get("/admin/stats")
# async def get_stats(tenant_id: Optional[str] = Depends(get_optional_tenant_id)):
#     # tenant_id may be None
#     if tenant_id:
#         # Get stats for specific tenant
#     else:
#         # Get global stats 