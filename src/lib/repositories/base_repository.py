"""
Base Repository Pattern Implementation

This module provides a base repository class that enforces tenant isolation
by automatically filtering database queries by tenant_id.
"""
from typing import Any, Dict, Generic, List, Optional, Type, TypeVar, Union

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

logger = structlog.get_logger(__name__)

# Type variable for the ORM model
ModelType = TypeVar("ModelType", bound=DeclarativeBase)


class BaseRepository(Generic[ModelType]):
    """
    Base repository with tenant isolation enforcement.
    
    This class provides common database operations while ensuring that
    tenant-specific data is properly isolated by automatically applying
    tenant_id filtering to all queries that involve tenant-specific models.
    """
    
    def __init__(
        self,
        model: Type[ModelType],
        db_session: AsyncSession,
        tenant_id: Optional[str] = None
    ):
        """
        Initialize the repository.
        
        Args:
            model: The SQLAlchemy model class this repository operates on
            db_session: Database session for executing queries
            tenant_id: The current tenant ID (None for tenant-agnostic operations)
        """
        self.model = model
        self.db = db_session
        self.tenant_id = tenant_id
        
        # Detect if this is a tenant-specific model (has tenant_id column)
        self.is_tenant_scoped = hasattr(model, 'tenant_id')
        
        if self.is_tenant_scoped and not tenant_id:
            logger.warning(
                f"Tenant-scoped model {model.__name__} used without tenant_id. "
                "This might indicate a security issue."
            )
    
    async def get_by_id(self, id: Any) -> Optional[ModelType]:
        """
        Get a single record by ID, respecting tenant isolation.
        
        Args:
            id: The primary key value
            
        Returns:
            The model instance if found, None otherwise
        """
        query = select(self.model).where(self.model.id == id)
        
        # Apply tenant filtering if this is a tenant-scoped model
        if self.is_tenant_scoped and self.tenant_id:
            query = query.where(self.model.tenant_id == self.tenant_id)
            
        result = await self.db.execute(query)
        return result.scalars().first()
    
    async def get_all(
        self, 
        skip: int = 0, 
        limit: int = 100,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[ModelType]:
        """
        Get multiple records with pagination and optional filtering.
        
        Args:
            skip: Number of records to skip (for pagination)
            limit: Maximum records to return
            filters: Optional dictionary of column=value filters to apply
            
        Returns:
            List of model instances
        """
        query = select(self.model)
        
        # Apply tenant filtering if this is a tenant-scoped model
        if self.is_tenant_scoped and self.tenant_id:
            query = query.where(self.model.tenant_id == self.tenant_id)
        
        # Apply additional filters if provided
        if filters:
            for column, value in filters.items():
                if hasattr(self.model, column):
                    query = query.where(getattr(self.model, column) == value)
        
        # Apply pagination
        query = query.offset(skip).limit(limit)
        
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def create(self, obj_in: Union[Dict[str, Any], ModelType]) -> ModelType:
        """
        Create a new record.
        
        Args:
            obj_in: The object data (dict or model instance)
            
        Returns:
            The created model instance
        """
        # Convert dict to model instance if needed
        if isinstance(obj_in, dict):
            data = obj_in.copy()
            
            # Enforce tenant_id if model is tenant-scoped
            if self.is_tenant_scoped and self.tenant_id:
                if 'tenant_id' in data and data['tenant_id'] != self.tenant_id:
                    logger.warning(
                        "Attempt to create record with different tenant_id than current context",
                        provided_tenant=data['tenant_id'],
                        current_tenant=self.tenant_id
                    )
                # Always set the tenant_id to the current tenant context
                data['tenant_id'] = self.tenant_id
                
            # Create the model instance
            obj = self.model(**data)
        else:
            obj = obj_in
            
            # Enforce tenant_id on model instance
            if self.is_tenant_scoped and self.tenant_id:
                if getattr(obj, 'tenant_id', None) != self.tenant_id:
                    logger.warning(
                        "Attempt to create record with different tenant_id than current context",
                        provided_tenant=getattr(obj, 'tenant_id', None),
                        current_tenant=self.tenant_id
                    )
                # Always set the tenant_id to the current tenant context
                setattr(obj, 'tenant_id', self.tenant_id)
        
        self.db.add(obj)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj
    
    async def update(self, id: Any, obj_in: Union[Dict[str, Any], ModelType]) -> Optional[ModelType]:
        """
        Update an existing record, respecting tenant isolation.
        
        Args:
            id: The primary key value
            obj_in: The updated data (dict or model instance)
            
        Returns:
            The updated model instance, or None if not found
        """
        # First get the existing object
        db_obj = await self.get_by_id(id)
        if not db_obj:
            return None
            
        # Tenant isolation check already done by get_by_id
        
        # Apply updates
        if isinstance(obj_in, dict):
            update_data = obj_in.copy()
            
            # Prevent changing tenant_id if model is tenant-scoped
            if self.is_tenant_scoped and 'tenant_id' in update_data:
                if update_data['tenant_id'] != self.tenant_id:
                    logger.warning(
                        "Attempt to change record's tenant_id",
                        current_tenant=self.tenant_id,
                        attempted_tenant=update_data['tenant_id']
                    )
                # Always keep the original tenant_id
                update_data['tenant_id'] = self.tenant_id
                
            # Update fields
            for key, value in update_data.items():
                setattr(db_obj, key, value)
        else:
            # Update from another model instance
            for key, value in obj_in.__dict__.items():
                if key != '_sa_instance_state' and key != 'id':
                    if key == 'tenant_id' and self.is_tenant_scoped:
                        # Don't allow changing tenant_id
                        continue
                    setattr(db_obj, key, value)
        
        self.db.add(db_obj)
        await self.db.commit()
        await self.db.refresh(db_obj)
        return db_obj
    
    async def delete(self, id: Any) -> bool:
        """
        Delete a record by ID, respecting tenant isolation.
        
        Args:
            id: The primary key value
            
        Returns:
            True if record was deleted, False if not found
        """
        # First get the existing object (which enforces tenant isolation)
        db_obj = await self.get_by_id(id)
        if not db_obj:
            return False
            
        await self.db.delete(db_obj)
        await self.db.commit()
        return True
        
    async def count(self, filters: Optional[Dict[str, Any]] = None) -> int:
        """
        Count records, respecting tenant isolation.
        
        Args:
            filters: Optional dictionary of column=value filters to apply
            
        Returns:
            Count of matching records
        """
        from sqlalchemy import func
        
        query = select(func.count()).select_from(self.model)
        
        # Apply tenant filtering if this is a tenant-scoped model
        if self.is_tenant_scoped and self.tenant_id:
            query = query.where(self.model.tenant_id == self.tenant_id)
        
        # Apply additional filters if provided
        if filters:
            for column, value in filters.items():
                if hasattr(self.model, column):
                    query = query.where(getattr(self.model, column) == value)
        
        result = await self.db.execute(query)
        return result.scalar() or 0 