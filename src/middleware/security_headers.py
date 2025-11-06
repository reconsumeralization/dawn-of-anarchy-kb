"""
Security Headers Middleware.

This middleware adds security-related HTTP headers to all responses
to improve the security posture of the application.
"""
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware that adds security headers to HTTP responses.
    
    These headers help prevent various attacks like XSS, clickjacking,
    MIME-type sniffing, etc.
    """
    
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """
        Process a request and add security headers to the response.
        
        Args:
            request: The incoming request
            call_next: Function to call the next middleware or endpoint
            
        Returns:
            The response with added security headers
        """
        # Process the request
        response = await call_next(request)
        
        # Add security headers
        headers = {
            # Prevent browsers from interpreting files as a different MIME type
            "X-Content-Type-Options": "nosniff",
            
            # Prevent clickjacking attacks
            "X-Frame-Options": "DENY",
            
            # Enable cross-site scripting filter in browser
            "X-XSS-Protection": "1; mode=block",
            
            # Control how much information the browser includes with referrers
            "Referrer-Policy": "strict-origin-when-cross-origin",
            
            # Prevent caching of sensitive information
            "Cache-Control": "no-store, max-age=0",
            "Pragma": "no-cache",
            
            # Content Security Policy - highly restrictive default
            # This should be customized based on your app's needs
            "Content-Security-Policy": self._get_content_security_policy(),
        }
        
        # Add the headers to the response
        for name, value in headers.items():
            response.headers[name] = value
        
        return response
    
    def _get_content_security_policy(self) -> str:
        """
        Get the Content Security Policy header value.
        
        Returns:
            A string containing the CSP header value
        """
        # Start with a restrictive policy
        directives = [
            "default-src 'self'",
            "img-src 'self' data:",
            "style-src 'self' 'unsafe-inline'",
            "script-src 'self'",
            "font-src 'self'",
            "connect-src 'self'",
            "frame-ancestors 'none'",
            "form-action 'self'",
            "base-uri 'self'",
            "object-src 'none'",
        ]
        
        # Join directives with semicolons
        return "; ".join(directives) 