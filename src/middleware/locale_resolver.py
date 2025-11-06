"""
Locale Resolution Middleware for FastAPI.

This middleware detects and sets the user's preferred locale based on multiple sources:
1. URL path prefix (/en/, /es/, etc.)
2. Query parameter (?lang=en)
3. Accept-Language header
4. User profile setting (requires authentication)
5. Tenant default setting
6. System default

The resolved locale is set in request.state for use throughout the request lifecycle.
"""

import logging
import re
from typing import Dict, List, Optional, Tuple, Callable, Set
from fastapi import Request, Response
from fastapi.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from config.settings import settings
from src.lib.localization import get_supported_locales, DEFAULT_LOCALE

logger = logging.getLogger(__name__)

class LocaleResolverMiddleware(BaseHTTPMiddleware):
    """
    Middleware that resolves the user's locale and sets it in request.state.
    
    The locale is resolved in the following order of precedence:
    1. URL path prefix (/en/, /es/, etc.)
    2. Query parameter (?lang=en)
    3. Accept-Language header
    4. User profile setting (if authenticated)
    5. Tenant default locale setting
    6. System default locale
    """
    
    def __init__(
        self, 
        app: ASGIApp, 
        supported_locales: Set[str] = None,
        url_prefix_enabled: bool = True,
        query_param_name: str = "lang",
        cookie_name: str = "preferred_locale",
        default_locale: str = DEFAULT_LOCALE,
    ):
        """
        Initialize the middleware with specified options.
        
        Args:
            app: The ASGI app
            supported_locales: Set of supported locale codes (e.g., {"en", "es", "fr"})
            url_prefix_enabled: Whether to check URL path prefix for locale
            query_param_name: Query parameter name for specifying locale
            cookie_name: Cookie name for storing preferred locale
            default_locale: Fallback locale if none is resolved
        """
        super().__init__(app)
        self.supported_locales = supported_locales or get_supported_locales()
        self.url_prefix_enabled = url_prefix_enabled
        self.query_param_name = query_param_name
        self.cookie_name = cookie_name
        self.default_locale = default_locale
        self.url_pattern = re.compile(f"^/({'|'.join(self.supported_locales)})/")
        
        logger.info(f"LocaleResolverMiddleware initialized with supported locales: {self.supported_locales}")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process the request, determine locale, and store it in request.state.
        
        Args:
            request: The incoming request
            call_next: The next middleware or endpoint handler
            
        Returns:
            The response from downstream handlers
        """
        # Initialize request.state.locale to None
        request.state.locale = None
        request.state.locale_source = None
        
        # 1. Check URL path prefix
        if self.url_prefix_enabled:
            locale_from_url = self._get_locale_from_url(request.url.path)
            if locale_from_url:
                request.state.locale = locale_from_url
                request.state.locale_source = "url_prefix"
                logger.debug(f"Locale from URL prefix: {locale_from_url}")
        
        # 2. Check query parameter if no locale from URL
        if not request.state.locale:
            locale_from_query = request.query_params.get(self.query_param_name)
            if locale_from_query and locale_from_query in self.supported_locales:
                request.state.locale = locale_from_query
                request.state.locale_source = "query_param"
                logger.debug(f"Locale from query param: {locale_from_query}")
        
        # 3. Check Accept-Language header if no locale from URL or query
        if not request.state.locale:
            locale_from_header = self._get_locale_from_header(request.headers.get("accept-language", ""))
            if locale_from_header:
                request.state.locale = locale_from_header
                request.state.locale_source = "accept_language"
                logger.debug(f"Locale from Accept-Language: {locale_from_header}")
        
        # 4. Check cookie if no locale from previous methods
        if not request.state.locale:
            locale_from_cookie = request.cookies.get(self.cookie_name)
            if locale_from_cookie and locale_from_cookie in self.supported_locales:
                request.state.locale = locale_from_cookie
                request.state.locale_source = "cookie"
                logger.debug(f"Locale from cookie: {locale_from_cookie}")
        
        # 5. Check user profile if authenticated (this requires async DB call)
        if not request.state.locale and hasattr(request.state, "user") and request.state.user:
            # This assumes auth middleware has run before and set user in state
            locale_from_user = await self._get_locale_from_user_profile(request.state.user)
            if locale_from_user:
                request.state.locale = locale_from_user
                request.state.locale_source = "user_profile"
                logger.debug(f"Locale from user profile: {locale_from_user}")
        
        # 6. Check tenant default if no locale from previous methods
        if not request.state.locale and hasattr(request.state, "tenant") and request.state.tenant:
            # This assumes tenant resolver middleware has run before
            locale_from_tenant = await self._get_locale_from_tenant(request.state.tenant)
            if locale_from_tenant:
                request.state.locale = locale_from_tenant
                request.state.locale_source = "tenant_default"
                logger.debug(f"Locale from tenant default: {locale_from_tenant}")
        
        # 7. Fall back to system default if nothing else worked
        if not request.state.locale:
            request.state.locale = self.default_locale
            request.state.locale_source = "system_default"
            logger.debug(f"Using system default locale: {self.default_locale}")
        
        # Log the final resolved locale
        logger.info(f"Resolved locale: {request.state.locale} (source: {request.state.locale_source})")
        
        # Process the request with the resolved locale
        response = await call_next(request)
        
        # If locale was specified in query param, store in cookie for future requests
        if request.state.locale_source == "query_param":
            response.set_cookie(
                key=self.cookie_name,
                value=request.state.locale,
                max_age=31536000,  # 1 year
                httponly=True,
                samesite="lax"
            )
            logger.debug(f"Set preferred locale cookie: {request.state.locale}")
        
        return response
    
    def _get_locale_from_url(self, path: str) -> Optional[str]:
        """Extract locale from URL path prefix if present and supported."""
        match = self.url_pattern.match(path)
        if match:
            locale = match.group(1)
            if locale in self.supported_locales:
                return locale
        return None
    
    def _get_locale_from_header(self, accept_language: str) -> Optional[str]:
        """
        Parse Accept-Language header and return best matching locale.
        
        Format: "en-US,en;q=0.9,es;q=0.8,fr;q=0.7"
        """
        if not accept_language:
            return None
            
        # Parse the Accept-Language header into (locale, quality) pairs
        locales_with_quality = []
        for part in accept_language.split(','):
            part = part.strip()
            if ';q=' in part:
                locale, q_part = part.split(';q=')
                try:
                    quality = float(q_part)
                except ValueError:
                    quality = 1.0
            else:
                locale = part
                quality = 1.0
                
            # Extract base language code (en-US -> en)
            base_locale = locale.split('-')[0].lower()
            locales_with_quality.append((base_locale, quality))
        
        # Sort by quality (highest first)
        locales_with_quality.sort(key=lambda x: x[1], reverse=True)
        
        # Find the first supported locale
        for locale, _ in locales_with_quality:
            if locale in self.supported_locales:
                return locale
                
        return None
    
    async def _get_locale_from_user_profile(self, user) -> Optional[str]:
        """
        Get locale from user profile if available.
        
        This is a placeholder implementation. In a real application,
        this would query the user profile from the database.
        """
        # Placeholder implementation - replace with actual user profile lookup
        if hasattr(user, "preferred_locale") and user.preferred_locale in self.supported_locales:
            return user.preferred_locale
        return None
    
    async def _get_locale_from_tenant(self, tenant) -> Optional[str]:
        """
        Get default locale for tenant if available.
        
        This is a placeholder implementation. In a real application,
        this would retrieve the tenant's default locale setting.
        """
        # Placeholder implementation - replace with actual tenant setting lookup
        if hasattr(tenant, "default_locale") and tenant.default_locale in self.supported_locales:
            return tenant.default_locale
        return None


# Function to add the middleware to FastAPI app
def add_locale_middleware(app):
    """
    Add the LocaleResolverMiddleware to a FastAPI application.
    
    Args:
        app: The FastAPI application instance
        
    Example:
        app = FastAPI()
        add_locale_middleware(app)
    """
    app.add_middleware(
        LocaleResolverMiddleware,
        supported_locales=get_supported_locales(),
        url_prefix_enabled=settings.i18n.url_prefix_enabled,
        query_param_name=settings.i18n.query_param_name,
        cookie_name=settings.i18n.cookie_name,
        default_locale=settings.i18n.default_locale,
    )
    logger.info("LocaleResolverMiddleware added to FastAPI application") 