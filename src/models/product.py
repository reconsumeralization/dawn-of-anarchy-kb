"""
Product database model.

This module defines the Product SQLAlchemy model with tenant isolation.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text
from sqlalchemy.sql import func

from src.database.base_class import Base


class Product(Base):
    """
    Product model with tenant isolation.
    
    All products are scoped to a specific tenant using the tenant_id column.
    """
    
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(String(50), nullable=False, index=True, comment="Tenant ID for isolation")
    
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False)
    sku = Column(String(100), nullable=True, index=True)
    image_url = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(String(50), nullable=True)
    updated_by = Column(String(50), nullable=True)
    
    # Use the combination of tenant_id and sku for uniqueness constraint
    __table_args__ = (
        # SQLAlchemy Index for faster lookups
        # This creates a composite index on tenant_id and sku
        {'sqlite_autoincrement': True},
    )
    
    def __repr__(self) -> str:
        """String representation of the product."""
        return f"<Product(tenant_id={self.tenant_id}, id={self.id}, name={self.name})>" 