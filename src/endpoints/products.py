"""
Product management API endpoints.

This module provides endpoints for creating, retrieving, updating, and deleting products,
with proper tenant isolation enforced.
"""
from typing import List, Optional, Any

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.lib.dependencies.tenant import get_tenant_id
from src.lib.pagination import Page, PaginationParams, get_pagination_params
from src.lib.filtering import SortParams, get_sort_params
from src.lib.repositories.base_repository import BaseRepository
from src.models.product import Product
from src.schemas.product import (
    ProductCreate,
    ProductRead,
    ProductUpdate,
)
from src.database.session import get_db

logger = structlog.get_logger(__name__)

router = APIRouter(
    prefix="/products",
    tags=["Products"],
)

class ProductRepository(BaseRepository[Product]):
    """Repository for Product model with tenant isolation."""
    pass

# Dependency to get product repository with tenant isolation
async def get_product_repository(
    tenant_id: str = Depends(get_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> ProductRepository:
    """Create a tenant-aware product repository."""
    return ProductRepository(Product, db, tenant_id)

@router.post(
    "/",
    response_model=ProductRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new product",
)
async def create_product(
    product_in: ProductCreate,
    repo: ProductRepository = Depends(get_product_repository),
) -> ProductRead:
    """
    Create a new product.
    
    The product will be associated with the current tenant.
    """
    product = await repo.create(product_in.dict())
    return ProductRead.from_orm(product)

@router.get(
    "/{product_id}",
    response_model=ProductRead,
    summary="Get a product by ID",
)
async def get_product(
    product_id: int,
    repo: ProductRepository = Depends(get_product_repository),
) -> ProductRead:
    """
    Get a product by ID.
    
    Only returns products belonging to the current tenant.
    """
    product = await repo.get_by_id(product_id)
    if not product:
        logger.warning("Product not found", product_id=product_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )
    return ProductRead.from_orm(product)

@router.get(
    "/",
    response_model=Page[ProductRead],
    summary="List products with pagination and filtering",
)
async def list_products(
    pagination: PaginationParams = Depends(get_pagination_params),
    sort_params: SortParams = Depends(get_sort_params),
    repo: ProductRepository = Depends(get_product_repository),
    name__ilike: Optional[str] = Query(None, description="Filter products by name (case-insensitive)"),
    min_price: Optional[float] = Query(None, description="Minimum price"),
    max_price: Optional[float] = Query(None, description="Maximum price"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
) -> Page[ProductRead]:
    """
    List products with pagination, filtering, and sorting.
    
    Only returns products belonging to the current tenant.
    """
    # Build filters dictionary
    filters = {}
    if name__ilike:
        filters["name__ilike"] = name__ilike
    if min_price is not None:
        filters["price__ge"] = min_price
    if max_price is not None:
        filters["price__le"] = max_price
    if is_active is not None:
        filters["is_active"] = is_active
    
    # Get products with tenant isolation automatically applied
    products = await repo.get_all(
        skip=pagination.offset,
        limit=pagination.limit,
        filters=filters,
    )
    
    # Get total count for pagination
    total = await repo.count(filters=filters)
    
    # Return paginated response
    return Page.create(
        items=[ProductRead.from_orm(product) for product in products],
        total=total,
        params=pagination,
    )

@router.put(
    "/{product_id}",
    response_model=ProductRead,
    summary="Update a product",
)
async def update_product(
    product_id: int,
    product_in: ProductUpdate,
    repo: ProductRepository = Depends(get_product_repository),
) -> ProductRead:
    """
    Update a product.
    
    Only updates products belonging to the current tenant.
    """
    product = await repo.update(product_id, product_in.dict(exclude_unset=True))
    if not product:
        logger.warning("Product not found for update", product_id=product_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )
    return ProductRead.from_orm(product)

@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a product",
)
async def delete_product(
    product_id: int,
    repo: ProductRepository = Depends(get_product_repository),
) -> None:
    """
    Delete a product.
    
    Only deletes products belonging to the current tenant.
    """
    deleted = await repo.delete(product_id)
    if not deleted:
        logger.warning("Product not found for deletion", product_id=product_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        ) 