"""
Pydantic models related to Permissions and Roles.
"""
from pydantic import BaseModel, Field, validator
from typing import List, Optional
from uuid import UUID
import datetime
import re

# --- Permissions Models ---

class PermissionBase(BaseModel):
    resource: str = Field(..., description="The resource the permission applies to (e.g., product, order).", example="product")
    action: str = Field(..., description="The action allowed on the resource (e.g., create, read, update).", example="read")
    scope: str = Field(..., description="The scope of the permission (e.g., own, tenant, any).", example="tenant")
    description_key: Optional[str] = Field(None, description="Localization key for the permission description.", example="perm_product_read_tenant_desc")
    description_default: Optional[str] = Field(None, description="Default description text.", example="Allows reading products within the tenant.")

    @validator('resource', 'action', 'scope')
    def must_be_lowercase_alphanumeric_underscore(cls, v):
        if not re.match(r'^[a-z0-9_]+$', v):
            raise ValueError('Must contain only lowercase letters, numbers, and underscores')
        return v

class PermissionCreate(PermissionBase):
    pass

class PermissionUpdate(PermissionBase):
    resource: Optional[str] = None
    action: Optional[str] = None
    scope: Optional[str] = None

class PermissionInDB(PermissionBase):
    id: UUID
    created_at: datetime.datetime
    updated_at: datetime.datetime
    deleted_at: Optional[datetime.datetime] = None

    class Config:
        from_attributes = True # Pydantic V2 compatibility

class Permission(PermissionInDB):
    """Permission representation for API responses."""
    pass

# --- Roles Models ---

class RoleBase(BaseModel):
    name: str = Field(..., min_length=3, max_length=100, description="Name of the role.", example="Product Manager")
    tenant_id: UUID = Field(..., description="The tenant this role belongs to.")
    description_key: Optional[str] = Field(None, description="Localization key for the role description.", example="role_product_manager_desc")
    description_default: Optional[str] = Field(None, description="Default description text.", example="Manages products within the tenant.")
    is_system_role: bool = Field(False, description="Indicates if it's a default system role (less editable).")
    parent_role_id: Optional[UUID] = Field(None, description="Optional parent role ID for hierarchy.")

class RoleCreate(RoleBase):
    permission_ids: List[UUID] = Field([], description="List of permission IDs to assign to this role.")

class RoleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=100)
    description_key: Optional[str] = None
    description_default: Optional[str] = None
    permission_ids: Optional[List[UUID]] = Field(None, description="Replace existing permissions with this list.")
    # tenant_id, is_system_role, parent_role_id are typically not updatable via standard API

class RoleInDBBase(RoleBase):
    id: UUID
    created_at: datetime.datetime
    updated_at: datetime.datetime
    deleted_at: Optional[datetime.datetime] = None

    class Config:
        from_attributes = True

class Role(RoleInDBBase):
    """Role representation including assigned permissions."""
    permissions: List[Permission] = [] # Populated after retrieval

class RoleBrief(RoleInDBBase):
    """Brief role representation without full permission details."""
    pass 