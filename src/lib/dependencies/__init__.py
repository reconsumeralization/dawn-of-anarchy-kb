"""
FastAPI dependency injection utilities.

This package provides various dependency functions for FastAPI routes.
"""

from .tenant import get_tenant_id, get_optional_tenant_id

__all__ = ["get_tenant_id", "get_optional_tenant_id"] 