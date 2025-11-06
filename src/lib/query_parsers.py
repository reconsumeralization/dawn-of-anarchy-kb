import logging
from typing import Optional, Dict, Any, Tuple
from uuid import UUID
from fastapi import Query, HTTPException, status
from fastapi import Depends
from pydantic import BaseModel, Field, validator

logger = logging.getLogger(__name__)

# Define constants for defaults and limits
DEFAULT_OFFSET = 0
DEFAULT_LIMIT = 20
MAX_LIMIT = 100
ALLOWED_SORT_FIELDS = {"created_at", "updated_at", "name", "price", "sku"}
DEFAULT_SORT_BY = "created_at"
DEFAULT_SORT_ORDER = "desc"

# Product list parameter parsing

class ParsedProductListParams(BaseModel):
    """
    Structured representation of validated and processed parameters for the product list endpoint.
    This provides a clean interface between the API layer and service layer.
    """
    skip: int
    limit: int
    sort_by: str
    sort_order: str
    filters: Dict[str, Any]  # Contains all filter parameters in a structured format

    class Config:
        arbitrary_types_allowed = True  # Needed for UUID

    @validator('sort_by')
    def validate_sort_by(cls, v):
        """Ensure sort_by is a valid field."""
        valid_fields = {'created_at', 'updated_at', 'name', 'price', 'sku', 'stock'}
        if v not in valid_fields:
            raise ValueError(f"sort_by must be one of: {', '.join(valid_fields)}")
        return v
    
    @validator('sort_order')
    def validate_sort_order(cls, v):
        """Ensure sort_order is 'asc' or 'desc'."""
        if v not in {'asc', 'desc'}:
            raise ValueError("sort_order must be 'asc' or 'desc'")
        return v

async def parse_product_list_params(
    # Pagination parameters
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    limit: int = Query(20, ge=1, le=100, description="Limit for pagination"),
    
    # Filter parameters
    category_id: Optional[UUID] = Query(None, description="Filter by category ID"),
    min_price: Optional[float] = Query(None, ge=0, description="Minimum price filter"),
    max_price: Optional[float] = Query(None, ge=0, description="Maximum price filter"),
    search_term: Optional[str] = Query(None, min_length=1, max_length=50, description="Search term for product name/description"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    sku: Optional[str] = Query(None, max_length=100, description="Filter by SKU"),
    
    # Sorting parameters
    sort_by: str = Query("created_at", description="Field to sort by"),
    sort_order: str = Query("desc", description="Sort order: asc or desc"),
) -> ParsedProductListParams:
    """
    Parse, validate, and normalize query parameters for product listing.
    
    This function:
    1. Validates parameter types and constraints
    2. Normalizes values where needed
    3. Structures filter parameters in a consistent format
    4. Returns a structured object for use by the service layer
    
    Args:
        offset: Number of items to skip for pagination
        limit: Maximum number of items to return
        category_id: Filter by category UUID
        min_price: Filter by minimum price
        max_price: Filter by maximum price
        search_term: Search in name and description fields
        is_active: Filter by product active status
        sku: Filter by exact SKU match
        sort_by: Field to sort by
        sort_order: Sort direction (asc/desc)
    
    Returns:
        ParsedProductListParams: Structured object with validated parameters
    """
    # Validation for min_price and max_price relationship
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValueError("min_price cannot be greater than max_price")
    
    # Build filters dictionary with non-None filter parameters
    filters = {}
    
    if category_id is not None:
        filters["category_id"] = category_id
    
    if min_price is not None:
        filters["min_price"] = min_price
    
    if max_price is not None:
        filters["max_price"] = max_price
    
    if search_term is not None:
        # Normalize search term (trim whitespace, lowercase for case-insensitive search)
        filters["search_term"] = search_term.strip()
    
    if is_active is not None:
        filters["is_active"] = is_active
        
    if sku is not None:
        filters["sku"] = sku.strip()
    
    # Normalize sort parameters
    sort_by = sort_by.lower()
    sort_order = sort_order.lower()
    
    # Log parsed parameters for debugging (exclude sensitive data if any)
    logger.debug(
        f"Parsed product list parameters: offset={offset}, limit={limit}, "
        f"filters={filters}, sort_by={sort_by}, sort_order={sort_order}"
    )
    
    return ParsedProductListParams(
        skip=offset,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
        filters=filters
    )

# Example usage within an endpoint (conceptual):
# from .query_parsers import parse_product_list_params, ParsedProductListParams
#
# @router.get("/")
# async def list_products(
#     params: ParsedProductListParams = Depends(parse_product_list_params),
#     # ... other dependencies like db, current_user
# ):
#     tenant_id = current_user.tenant_id
#     # Use params.skip, params.limit, params.sort_by, params.sort_order, params.filters
#     # Pass these validated params to the service layer
#     # ... 