"""
Pagination utilities for API endpoints.

This module provides standardized pagination for all API endpoints
that return collections of items.
"""
from dataclasses import dataclass
from typing import Generic, List, Optional, TypeVar, Dict, Any

from fastapi import Query
from pydantic import BaseModel, Field, create_model

# Type variable for the paginated item type
T = TypeVar("T")


@dataclass
class PaginationParams:
    """
    Pagination parameters for query operations.
    
    Attributes:
        page: Current page number (1-indexed)
        page_size: Number of items per page
        offset: Calculated offset for SQL LIMIT/OFFSET
        limit: Calculated limit for SQL LIMIT/OFFSET
    """
    
    page: int = 1
    page_size: int = 10
    
    @property
    def offset(self) -> int:
        """Calculate SQL OFFSET from page and page_size."""
        return (self.page - 1) * self.page_size
    
    @property
    def limit(self) -> int:
        """Return SQL LIMIT (same as page_size)."""
        return self.page_size


def get_pagination_params(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=100, description="Items per page")
) -> PaginationParams:
    """
    FastAPI dependency for getting pagination parameters from query string.
    
    Args:
        page: Page number (1-indexed)
        page_size: Number of items per page
        
    Returns:
        PaginationParams object with the specified pagination parameters
    """
    return PaginationParams(page=page, page_size=page_size)


class Page(BaseModel, Generic[T]):
    """
    Paginated response wrapper.
    
    Attributes:
        items: List of paginated items
        total: Total number of items across all pages
        page: Current page number
        page_size: Number of items per page
        pages: Total number of pages
    """
    
    items: List[T]
    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    pages: int = Field(..., description="Total number of pages")
    
    @classmethod
    def create(cls, items: List[T], total: int, params: PaginationParams) -> "Page[T]":
        """
        Create a Page instance with calculated pagination values.
        
        Args:
            items: List of items for the current page
            total: Total number of items across all pages
            params: Pagination parameters used for the query
            
        Returns:
            Page instance with the items and pagination information
        """
        # Calculate total pages (ceiling division)
        pages = (total + params.page_size - 1) // params.page_size if params.page_size > 0 else 0
        
        return cls(
            items=items,
            total=total,
            page=params.page,
            page_size=params.page_size,
            pages=pages
        )
    
    def dict_with_next_prev(self) -> Dict[str, Any]:
        """
        Get dictionary representation with next/prev page info.
        
        Returns:
            Dictionary with standard fields plus next and prev info
        """
        result = self.dict()
        
        # Add next page info if available
        if self.page < self.pages:
            result["next"] = {
                "page": self.page + 1,
                "page_size": self.page_size
            }
        else:
            result["next"] = None
            
        # Add previous page info if available
        if self.page > 1:
            result["prev"] = {
                "page": self.page - 1,
                "page_size": self.page_size
            }
        else:
            result["prev"] = None
            
        return result 