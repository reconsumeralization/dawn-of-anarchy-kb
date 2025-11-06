# --- Product Definition for Test Context ---

from uuid import UUID
from datetime import datetime
from decimal import Decimal
from typing import Optional

class Product:
    """
    Product entity definition for testing purposes.
    """
    def __init__(
        self,
        id: UUID,
        tenant_id: UUID,
        name: str,
        description: str,
        sku: str,
        price: Decimal,
        stock: int,
        is_active: bool,
        created_at: datetime,
        updated_at: datetime,
        category_id: Optional[UUID] = None
    ):
        self.id = id
        self.tenant_id = tenant_id
        self.name = name
        self.description = description
        self.sku = sku
        self.price = price
        self.stock = stock
        self.is_active = is_active
        self.created_at = created_at
        self.updated_at = updated_at
        self.category_id = category_id

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "name": self.name,
            "description": self.description,
            "sku": self.sku,
            "price": float(self.price),
            "stock": self.stock,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "category_id": str(self.category_id) if self.category_id else None,
        }

    def __eq__(self, other):
        if not isinstance(other, Product):
            return False
        return self.to_dict() == other.to_dict()

# End of product definition.