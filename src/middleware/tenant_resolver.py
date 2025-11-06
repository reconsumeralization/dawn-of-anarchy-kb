"""
Tenant Resolver Middleware — Dawn of Anarchy

Extracts tenant context from incoming requests (e.g., from auth token, subdomain, or header).
"""

from typing import Optional

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from config.settings import settings
from src.exceptions.api_exceptions import TenantNotFoundException

# Configure structured logger
logger = structlog.get_logger(__name__)


class TenantResolverMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp):
        super().__init__(app)
        # Paths that don't require tenant context (e.g., health checks, auth endpoints)
        self.tenant_exempt_paths = [
            "/",
            "/health",
            "/metrics",
            "/auth/login",
            "/auth/register",
            "/docs",
            "/redoc",
            "/openapi.json",
            "/static"
        ]

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Initialize tenant_id to None
        tenant_id: Optional[str] = None

        # Skip tenant resolution for exempt paths
        if self._is_exempt_path(request.url.path):
            logger.debug(f"Path {request.url.path} is exempt from tenant resolution")
            return await call_next(request)

        # --- Tenant Identification Logic ---
        # Implement logic based on settings.tenant.resolver_mode

        if settings.tenant.resolver_mode == "header":
            tenant_id = await self._resolve_from_header(request)
        elif settings.tenant.resolver_mode == "subdomain":
            tenant_id = await self._resolve_from_subdomain(request)
        elif settings.tenant.resolver_mode == "token":
            tenant_id = await self._resolve_from_token(request)
        else:
            logger.warning(f"Unknown tenant resolver mode: {settings.tenant.resolver_mode}")

        # --- Validation ---
        if tenant_id:
            try:
                is_valid = await self.is_valid_tenant(tenant_id)
                if not is_valid:
                    logger.warning(f"Invalid tenant ID identified: {tenant_id}")
                    tenant_id = None
                    # If tenant validation fails on a tenant-required path, 
                    # raise exception rather than proceeding with null tenant
                    if self._is_tenant_required_path(request.url.path):
                        raise TenantNotFoundException(tenant_id=tenant_id)
            except Exception as e:
                logger.error(f"Error validating tenant {tenant_id}: {str(e)}")
                tenant_id = None
                # Raised if validation threw an error and tenant is required
                if self._is_tenant_required_path(request.url.path):
                    raise TenantNotFoundException(tenant_id=tenant_id)
        elif self._is_tenant_required_path(request.url.path):
            # No tenant ID found for a path that requires one
            logger.warning(f"No tenant ID found for tenant-required path: {request.url.path}")
            raise TenantNotFoundException()

        # --- Attach to Request State --- 
        # Make the resolved tenant_id available to dependencies and endpoints
        request.state.tenant_id = tenant_id
        logger.debug(f"Attaching tenant_id='{tenant_id}' to request state for path {request.url.path}")

        # Add tenant ID to all structlog messages for this request
        structlog.contextvars.bind_contextvars(tenant_id=tenant_id)

        try:
            response = await call_next(request)
            return response
        finally:
            # Clear tenant from context vars after request completes
            structlog.contextvars.unbind_contextvars("tenant_id")

    async def _resolve_from_header(self, request: Request) -> Optional[str]:
        """Extract tenant ID from request header."""
        header_name = settings.tenant.header_name
        if not header_name:
            logger.warning("Tenant resolver mode is 'header' but TENANT_HEADER_NAME is not set.")
            return None
            
        tenant_id = request.headers.get(header_name.lower())
        if tenant_id:
            logger.debug(f"Tenant ID found in header '{header_name}': {tenant_id}")
        else:
            logger.debug(f"Tenant header '{header_name}' not found or empty.")
        
        return tenant_id
        
    async def _resolve_from_subdomain(self, request: Request) -> Optional[str]:
        """Extract tenant ID from subdomain."""
        host = request.url.hostname
        # Implement robust subdomain extraction logic
        parts = host.split('.') if host else []
        if len(parts) > 2 and parts[0] != 'www':  # Basic check
            tenant_id = parts[0]
            logger.debug(f"Tenant ID found in subdomain: {tenant_id}")
            return tenant_id
        else:
            logger.debug(f"Could not extract tenant ID from hostname: {host}")
            return None

    async def _resolve_from_token(self, request: Request) -> Optional[str]:
        """Extract tenant ID from authenticated user token/state."""
        user_info = getattr(request.state, 'user', None)  # Example state property set by auth
        if user_info and hasattr(user_info, 'tenant_id'):
            tenant_id = user_info.tenant_id
            logger.debug(f"Tenant ID found in authenticated user token/state: {tenant_id}")
            return tenant_id
        else:
            logger.debug("Tenant resolver mode is 'token', but no authenticated user/tenant info found in request.state.")
            return None

    async def is_valid_tenant(self, tenant_id: str) -> bool:
        """
        Check if tenant ID exists and is active.
        
        This implementation should be replaced with a proper database or cache lookup
        in production. For now, we'll mock the validation with a simple check.
        """
        # TODO: Replace with actual database/cache lookup in repository
        # Example implementation:
        # from src.repositories.tenant_repository import TenantRepository
        # tenant_repo = TenantRepository()
        # return await tenant_repo.is_active_tenant(tenant_id)
        
        if not tenant_id or len(tenant_id) < 3:
            # Basic validation - tenant ID must be at least 3 chars
            logger.warning(f"Tenant ID failed basic validation: {tenant_id}")
            return False
            
        # In a real implementation, we'd check the database
        # For now, assume all properly formatted tenant IDs are valid
        logger.debug(f"Tenant ID passed validation: {tenant_id}")
        return True
        
    def _is_exempt_path(self, path: str) -> bool:
        """Check if the path is exempt from tenant resolution."""
        return any(path.startswith(exempt_path) for exempt_path in self.tenant_exempt_paths)
        
    def _is_tenant_required_path(self, path: str) -> bool:
        """
        Check if the path requires a tenant.
        For now, any non-exempt path requires a tenant.
        """
        return not self._is_exempt_path(path) 