"""
Product Pydantic schemas for API request/response validation.

This module defines the Pydantic models for product API endpoints.
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, validator


class ProductBase(BaseModel):
    """Base schema for product data."""
    
    name: str = Field(..., min_length=1, max_length=255, description="Product name")
    description: Optional[str] = Field(None, description="Product description")
    price: float = Field(..., ge=0, description="Product price")
    sku: Optional[str] = Field(None, max_length=100, description="Stock keeping unit")
    image_url: Optional[str] = Field(None, max_length=255, description="URL to product image")
    is_active: bool = Field(True, description="Whether the product is active")


class ProductCreate(ProductBase):
    """Schema for creating a new product."""
    
    @validator('price')
    def validate_price(cls, v: float) -> float:
        """Validate that price is positive and has at most 2 decimal places."""
        if v < 0:
            raise ValueError("Price must be non-negative")
        
        # Ensure price has at most 2 decimal places
        str_v = str(v)
        if '.' in str_v:
            if len(str_v.split('.')[1]) > 2:
                raise ValueError("Price must have at most 2 decimal places")
        
        return v


class ProductUpdate(BaseModel):
    """Schema for updating an existing product."""
    
    # All fields are optional for update operations
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Product name")
    description: Optional[str] = Field(None, description="Product description")
    price: Optional[float] = Field(None, ge=0, description="Product price")
    sku: Optional[str] = Field(None, max_length=100, description="Stock keeping unit")
    image_url: Optional[str] = Field(None, max_length=255, description="URL to product image")
    is_active: Optional[bool] = Field(None, description="Whether the product is active")
    
    @validator('price')
    def validate_price(cls, v: Optional[float]) -> Optional[float]:
        """Validate that price is positive and has at most 2 decimal places."""
        if v is None:
            return v
            
        if v < 0:
            raise ValueError("Price must be non-negative")
        
        # Ensure price has at most 2 decimal places
        str_v = str(v)
        if '.' in str_v:
            if len(str_v.split('.')[1]) > 2:
                raise ValueError("Price must have at most 2 decimal places")
        
        return v


class ProductRead(ProductBase):
    """Schema for reading product data."""
    
    id: int
    created_at: datetime
    updated_at: datetime
    
    model_config = {
        "from_attributes": True,  # Allow conversion from ORM objects (formerly orm_mode)
        "json_schema_extra": {    # Formerly schema_extra
            "example": {
                "id": 1,
                "name": "Sample Product",
                "description": "This is a sample product description.",
                "price": 19.99,
                "sku": "SAMPLE-001",
                "image_url": "https://example.com/images/sample.jpg",
                "is_active": True,
                "created_at": "2023-01-01T12:00:00Z",
                "updated_at": "2023-01-01T12:00:00Z"
            }
        }
    } 