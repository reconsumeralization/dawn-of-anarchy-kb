"""
API Exceptions for consistent error handling.

This module defines a hierarchy of exceptions for the API to ensure consistent 
error responses across all endpoints.
"""

from typing import Any, Dict, List, Optional, Union
import traceback
import uuid
import time

from fastapi import HTTPException, status

class APIException(HTTPException):
    """
    Base exception class for all API errors.
    
    Extends FastAPI's HTTPException to provide consistent error structure.
    """

    def __init__(
        self,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail: str = "An unexpected error occurred.",
        headers: Optional[Dict[str, str]] = None,
        error_code: str = "internal_error",
        error_data: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize the exception.
        
        Args:
            status_code: HTTP status code
            detail: Human-readable error message
            headers: Optional HTTP headers for the response
            error_code: Machine-readable error code
            error_data: Additional structured error data
        """
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.error_code = error_code
        self.error_data = error_data or {}
        self.timestamp = time.time()
        self.error_id = str(uuid.uuid4())

    def to_error_response(self) -> Dict[str, Any]:
        """
        Convert exception to a standardized error response.
        
        Returns:
            Dict with structured error information
        """
        response = {
            "error": {
                "status_code": self.status_code,
                "error_code": self.error_code,
                "message": self.detail,
                "error_id": self.error_id,
                "timestamp": self.timestamp,
            }
        }
        
        # Include additional error data if present
        if self.error_data:
            response["error"]["data"] = self.error_data
            
        return response

# ------------------------------------------------
# 400 Bad Request Errors
# ------------------------------------------------

class ValidationError(APIException):
    """Exception for request validation errors."""
    
    def __init__(
        self,
        detail: str = "Validation error in request data.",
        field_errors: Optional[Dict[str, List[str]]] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            field_errors: Dictionary mapping field names to error messages
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
            error_code="validation_error",
            error_data={"field_errors": field_errors} if field_errors else {},
            **kwargs
        )

class MissingParameterError(APIException):
    """Exception for missing required parameters."""
    
    def __init__(
        self,
        detail: str = "Required parameter is missing.",
        parameter: Optional[str] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            parameter: The name of the missing parameter
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
            error_code="missing_parameter",
            error_data={"parameter": parameter} if parameter else {},
            **kwargs
        )

class InvalidParameterError(APIException):
    """Exception for invalid parameter values."""
    
    def __init__(
        self,
        detail: str = "Parameter has an invalid value.",
        parameter: Optional[str] = None,
        value: Optional[Any] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            parameter: The name of the invalid parameter
            value: The invalid value provided
            **kwargs: Additional keyword arguments
        """
        error_data = {}
        if parameter:
            error_data["parameter"] = parameter
        if value is not None:
            error_data["provided_value"] = str(value)
            
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
            error_code="invalid_parameter",
            error_data=error_data,
            **kwargs
        )

# ------------------------------------------------
# 401 Unauthorized Errors
# ------------------------------------------------

class UnauthorizedError(APIException):
    """Exception for authentication failures."""
    
    def __init__(
        self,
        detail: str = "Authentication required.",
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            error_code="unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
            **kwargs
        )

class InvalidCredentialsError(UnauthorizedError):
    """Exception for invalid credentials."""
    
    def __init__(
        self,
        detail: str = "Invalid credentials provided.",
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            detail=detail,
            error_code="invalid_credentials",
            **kwargs
        )

class TokenExpiredError(UnauthorizedError):
    """Exception for expired tokens."""
    
    def __init__(
        self,
        detail: str = "Authentication token has expired.",
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            detail=detail,
            error_code="token_expired",
            **kwargs
        )

# ------------------------------------------------
# 403 Forbidden Errors
# ------------------------------------------------

class ForbiddenError(APIException):
    """Exception for permission errors."""
    
    def __init__(
        self,
        detail: str = "You do not have permission to perform this action.",
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            error_code="forbidden",
            **kwargs
        )

class InsufficientScopeError(ForbiddenError):
    """Exception for insufficient token scope."""
    
    def __init__(
        self,
        detail: str = "Token has insufficient scope.",
        required_scope: Optional[str] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            required_scope: The scope required for the action
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            detail=detail,
            error_code="insufficient_scope",
            error_data={"required_scope": required_scope} if required_scope else {},
            **kwargs
        )

# ------------------------------------------------
# 404 Not Found Errors
# ------------------------------------------------

class ResourceNotFoundError(APIException):
    """Exception for missing resources."""
    
    def __init__(
        self,
        detail: str = "The requested resource was not found.",
        resource_type: Optional[str] = None,
        resource_id: Optional[Union[str, int]] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            resource_type: The type of resource not found
            resource_id: The ID of the resource not found
            **kwargs: Additional keyword arguments
        """
        error_data = {}
        if resource_type:
            error_data["resource_type"] = resource_type
        if resource_id is not None:
            error_data["resource_id"] = resource_id
            
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
            error_code="resource_not_found",
            error_data=error_data,
            **kwargs
        )

class TenantNotFoundException(APIException):
    """Exception for missing tenant."""
    
    def __init__(
        self,
        detail: str = "The requested tenant was not found.",
        tenant_id: Optional[str] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            tenant_id: The ID of the tenant not found
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
            error_code="tenant_not_found",
            error_data={"tenant_id": tenant_id} if tenant_id else {},
            **kwargs
        )

# ------------------------------------------------
# 409 Conflict Errors
# ------------------------------------------------

class ResourceConflictError(APIException):
    """Exception for resource conflicts (e.g., duplicate resources)."""
    
    def __init__(
        self,
        detail: str = "The request conflicts with the current state of the resource.",
        resource_type: Optional[str] = None,
        resource_id: Optional[Union[str, int]] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            resource_type: The type of resource with a conflict
            resource_id: The ID of the resource with a conflict
            **kwargs: Additional keyword arguments
        """
        error_data = {}
        if resource_type:
            error_data["resource_type"] = resource_type
        if resource_id is not None:
            error_data["resource_id"] = resource_id
            
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
            error_code="resource_conflict",
            error_data=error_data,
            **kwargs
        )

# ------------------------------------------------
# 422 Unprocessable Entity Errors
# ------------------------------------------------

class BusinessLogicError(APIException):
    """Exception for business logic violations."""
    
    def __init__(
        self,
        detail: str = "The request violates business rules.",
        code: str = "business_logic_error",
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            code: Specific business rule error code
            **kwargs: Additional keyword arguments
        """
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail,
            error_code=code,
            **kwargs
        )

# ------------------------------------------------
# 429 Too Many Requests Errors
# ------------------------------------------------

class RateLimitExceededError(APIException):
    """Exception for rate limit exceeded."""
    
    def __init__(
        self,
        detail: str = "Rate limit exceeded.",
        retry_after: Optional[int] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            retry_after: Seconds to wait before retrying
            **kwargs: Additional keyword arguments
        """
        headers = {}
        if retry_after is not None:
            headers["Retry-After"] = str(retry_after)
            
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            error_code="rate_limit_exceeded",
            headers=headers,
            error_data={"retry_after": retry_after} if retry_after is not None else {},
            **kwargs
        )

# ------------------------------------------------
# 500 Internal Server Error
# ------------------------------------------------

class InternalServerError(APIException):
    """Exception for internal server errors."""
    
    def __init__(
        self,
        detail: str = "An internal server error occurred.",
        include_traceback: bool = False,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            include_traceback: Whether to include the traceback in non-production environments
            **kwargs: Additional keyword arguments
        """
        error_data = {}
        
        # Include traceback in non-production environments if requested
        if include_traceback:
            from config.settings import settings
            if settings.app_env != "production":
                error_data["traceback"] = traceback.format_exc()
            
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
            error_code="internal_server_error",
            error_data=error_data,
            **kwargs
        )

# ------------------------------------------------
# 503 Service Unavailable Errors
# ------------------------------------------------

class ServiceUnavailableError(APIException):
    """Exception for service unavailability."""
    
    def __init__(
        self,
        detail: str = "The service is temporarily unavailable.",
        retry_after: Optional[int] = None,
        **kwargs
    ):
        """
        Initialize the exception.
        
        Args:
            detail: Human-readable error message
            retry_after: Seconds to wait before retrying
            **kwargs: Additional keyword arguments
        """
        headers = {}
        if retry_after is not None:
            headers["Retry-After"] = str(retry_after)
            
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
            error_code="service_unavailable",
            headers=headers,
            error_data={"retry_after": retry_after} if retry_after is not None else {},
            **kwargs
        )

# Example Usage (in application code):
#
# from .api_exceptions import NotFoundException, ValidationException
#
# async def get_product(product_id: str):
#     product = await db_service.find_product(product_id)
#     if not product:
#         raise NotFoundException(resource_type="Product", resource_id=product_id)
#     return product
#
# async def create_user(user_data: UserCreateSchema):
#     if await db_service.user_exists(user_data.email):
#         raise ValidationException(
#             details=[{"field": "email", "issue": "Email already registered."}],
#             status_code=status.HTTP_409_CONFLICT, # Override status if needed
#             code="DUPLICATE_EMAIL" # Override code if needed
#         )
#     # ... create user 