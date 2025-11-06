"""
Repository pattern implementations for database access.

This package provides repository classes that handle database operations
while enforcing tenant isolation and implementing business logic for database access.
"""

from .base_repository import BaseRepository

__all__ = ["BaseRepository"] 