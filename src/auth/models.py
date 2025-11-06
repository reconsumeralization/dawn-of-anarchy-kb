"""
Pydantic models related to Users, API Keys, OAuth Clients, and Sessions.
"""
from pydantic import BaseModel, Field, EmailStr, HttpUrl, validator
from typing import List, Optional, Dict, Literal
from uuid import UUID
import datetime

# Import Role models for linking
from src.permissions.models import Role, RoleBrief, Permission # Use RoleBrief where full details aren't needed

# --- User Models ---

class UserStatus(str):
    PENDING = "pending"
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"

class UserBase(BaseModel):
    email: EmailStr = Field(..., description="User's unique email address.", example="user@example.com")
    tenant_id: UUID = Field(..., description="The tenant this user belongs to.")
    full_name: Optional[str] = Field(None, max_length=255, description="User's full name.", example="John Doe")
    status: str = Field(UserStatus.PENDING, description="User account status.", example=UserStatus.ACTIVE)
    mfa_enabled: bool = Field(False, description="Whether Multi-Factor Authentication is enabled.")
    # Note: hashed_password, mfa_secret, etc. are handled separately, not in base API models

class UserCreate(UserBase):
    password: str = Field(..., min_length=8, description="User's password (will be hashed).", example="Str0ngP@ssw0rd!")
    # Roles can be assigned upon creation or later
    role_ids: List[UUID] = Field([], description="List of role IDs to initially assign to the user.")

class UserUpdate(BaseModel):
    # Only allow updating certain fields
    full_name: Optional[str] = Field(None, max_length=255)
    status: Optional[str] = None # Allow status changes via API?
    mfa_enabled: Optional[bool] = None
    # Password changes require a separate endpoint/flow
    # Role changes require a separate endpoint/flow

class UserInDBBase(UserBase):
    id: UUID
    email_verified_at: Optional[datetime.datetime] = None
    last_login_at: Optional[datetime.datetime] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    deleted_at: Optional[datetime.datetime] = None
    # Exclude sensitive fields like hashed_password from default API responses

    class Config:
        from_attributes = True

class User(UserInDBBase):
    """Full user representation for API responses, including roles."""
    roles: List[RoleBrief] = [] # Use RoleBrief for efficiency
    # Optionally include calculated/resolved permissions here if needed frequently
    # permissions: List[Permission] = []

class UserWithTenant(User):
    """User representation including basic tenant info (if needed)."""
    # tenant: Optional[TenantBrief] = None # Example if you have a Tenant model
    pass

# --- API Key Models ---

class APIKeyStatus(str):
    ACTIVE = "active"
    REVOKED = "revoked"

class APIKeyBase(BaseModel):
    tenant_id: UUID = Field(..., description="The tenant this API key belongs to.")
    user_id: Optional[UUID] = Field(None, description="Optional user associated with this key.")
    name: str = Field(..., min_length=3, max_length=100, description="User-friendly name for the API key.", example="My Integration Key")
    scopes: Optional[List[str]] = Field(None, description="List of permission strings or role names granted to this key.", example=["product:read:tenant", "order:create:own"]) # Example permission strings
    expires_at: Optional[datetime.datetime] = Field(None, description="Optional expiration timestamp for the key.")

class APIKeyCreate(APIKeyBase):
    pass # Input model, the actual key is generated server-side

class APIKeyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=100)
    scopes: Optional[List[str]] = None
    status: Optional[Literal[APIKeyStatus.ACTIVE, APIKeyStatus.REVOKED]] = None
    # expires_at could potentially be updated

class APIKeyInDB(APIKeyBase):
    """Database representation of an API key."""
    id: UUID
    key_prefix: str = Field(..., description="The prefix part of the API key.")
    hashed_key: str = Field(..., description="The hashed secret part of the API key.")
    status: str = Field(APIKeyStatus.ACTIVE, description="API key status.")
    last_used_at: Optional[datetime.datetime] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    deleted_at: Optional[datetime.datetime] = None

    class Config:
        from_attributes = True

class APIKey(APIKeyInDB):
    """API Key representation for listing/retrieval (excludes secret)."""
    pass

class APIKeyCreateResponse(APIKey):
    """Response after creating an API key, includes the raw key ONLY this one time."""
    raw_key: str = Field(..., description="The full API key secret. This is only shown once upon creation.", example="sk_live_a1b2c3d4e5f6...")

# --- OAuth2 Client Models ---

GrantType = Literal["authorization_code", "refresh_token", "client_credentials"]

class OAuthClientBase(BaseModel):
    tenant_id: UUID = Field(..., description="The tenant this OAuth client belongs to.")
    client_name: str = Field(..., min_length=3, max_length=100, description="User-friendly name for the client application.", example="My Web App")
    redirect_uris: Optional[List[HttpUrl]] = Field(None, description="List of allowed redirect URIs for authorization code flow.")
    allowed_grant_types: List[GrantType] = Field(..., description="List of OAuth2 grant types allowed for this client.", example=["authorization_code", "refresh_token"])
    allowed_scopes: Optional[List[str]] = Field(None, description="List of permission scopes this client is allowed to request.", example=["profile", "orders:read"])
    pkce_required: bool = Field(True, description="Whether PKCE is mandatory for this client.")
    token_lifespan_seconds: int = Field(3600, description="Requested access token lifetime in seconds.", example=3600)
    refresh_token_lifespan_seconds: Optional[int] = Field(86400 * 7, description="Requested refresh token lifetime in seconds (optional).") # Default 7 days

class OAuthClientCreate(OAuthClientBase):
    # client_id and client_secret generated server-side
    pass

class OAuthClientUpdate(BaseModel):
    client_name: Optional[str] = Field(None, min_length=3, max_length=100)
    redirect_uris: Optional[List[HttpUrl]] = None
    allowed_grant_types: Optional[List[GrantType]] = None
    allowed_scopes: Optional[List[str]] = None
    pkce_required: Optional[bool] = None
    token_lifespan_seconds: Optional[int] = None
    refresh_token_lifespan_seconds: Optional[int] = None
    # Secret rotation handled via separate endpoint

class OAuthClientInDB(OAuthClientBase):
    id: UUID
    client_id: str = Field(..., description="Public client identifier.")
    # hashed_client_secret excluded
    secret_expires_at: Optional[datetime.datetime] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    deleted_at: Optional[datetime.datetime] = None

    class Config:
        from_attributes = True

class OAuthClient(OAuthClientInDB):
    """OAuth Client representation for listing/retrieval (excludes secret)."""
    pass

class OAuthClientCreateResponse(OAuthClient):
    """Response after creating an OAuth client, includes the secret ONLY this one time (if applicable)."""
    client_secret: Optional[str] = Field(None, description="The client secret for confidential clients. Only shown once.", example="cs_a1b2c3d4e5f6...")

# --- Session Models ---

class SessionBase(BaseModel):
    user_id: UUID
    tenant_id: UUID
    ip_address: Optional[str] = Field(None, description="IP address associated with the session.")
    user_agent: Optional[str] = Field(None, description="User agent string from the client.")

class SessionInDB(SessionBase):
    id: UUID # Session ID
    last_activity_at: datetime.datetime
    expires_at: datetime.datetime
    created_at: datetime.datetime
    revoked_at: Optional[datetime.datetime] = None

    class Config:
        from_attributes = True

class Session(SessionInDB):
    """Server-side session representation."""
    pass

# --- Token Models (used in OAuth/Auth flows) ---

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: Optional[int] = None # Recommended for OAuth2
    refresh_token: Optional[str] = None
    scope: Optional[str] = None # Space-delimited list of scopes

class JWTPayload(BaseModel):
    sub: str # Subject (usually user_id)
    tid: str # Tenant ID
    # Standard claims
    exp: int # Expiration time (Unix timestamp)
    iat: int # Issued at (Unix timestamp)
    jti: str # JWT ID (unique identifier for this token)
    # Custom claims
    roles: List[str] = []
    perms: List[str] = []
    device_id: Optional[str] = None # Optional device identifier
    # Add other claims as needed (e.g., name, email)

# --- Principal Models (Representing Authenticated Identity) ---

class UserPrincipal(BaseModel):
    """Represents an authenticated user principal."""
    id: UUID
    tenant_id: UUID
    email: EmailStr
    roles: List[str] = []
    permissions: List[str] = [] # Resolved permissions
    is_authenticated: bool = True
    # Add other relevant details like device_id if available from session/token

class APIKeyPrincipal(BaseModel):
    """Authentication principal derived from an API key."""
    key_id: UUID
    tenant_id: UUID
    user_id: Optional[UUID] = None
    scopes: List[str] = []
    permissions: List[str] = []
    is_authenticated: bool = True 