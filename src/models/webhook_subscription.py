import logging
from uuid import UUID, uuid4
from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field, HttpUrl, validator, constr
from enum import Enum

from src.events.types import WebhookEventType, is_valid_event_type  # Import the event types and validation function

logger = logging.getLogger(__name__)

# Generate a secure secret by default
# In a real app, ensure this uses a cryptographically secure source
DEFAULT_SECRET_LENGTH = 32

class WebhookStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DISABLED = "disabled" # e.g., due to excessive failures

class WebhookSubscriptionBase(BaseModel):
    tenant_id: UUID
    url: HttpUrl = Field(..., description="The HTTPS URL to send the webhook payload to.")
    subscribed_events: List[WebhookEventType] = Field(..., description="List of event types this webhook subscribes to.")
    description: Optional[constr(max_length=255)] = Field(None, description="Optional description for the webhook.")
    status: WebhookStatus = Field(WebhookStatus.ACTIVE, description="Status of the webhook subscription.")

    @validator('subscribed_events', pre=True, each_item=True)
    def check_event_type(cls, v):
        if not is_valid_event_type(v):
            raise ValueError(f"Invalid event type: {v}")
        return v

class WebhookSubscriptionCreate(WebhookSubscriptionBase):
    # Secret is generated on creation, not provided by user typically
    # User might be shown the secret once upon creation
    pass # Inherits all fields needed for creation from Base

class WebhookSubscriptionUpdate(BaseModel):
    # Only allow updating specific fields
    url: Optional[HttpUrl] = None
    subscribed_events: Optional[List[WebhookEventType]] = None
    description: Optional[constr(max_length=255)] = None
    status: Optional[WebhookStatus] = None

    @validator('subscribed_events', pre=True, each_item=True)
    def check_event_type_update(cls, v):
        if v is not None and not is_valid_event_type(v):
             raise ValueError(f"Invalid event type: {v}")
        return v

class WebhookSubscriptionRead(WebhookSubscriptionBase):
    id: UUID
    # Exclude secret from default read operations for security
    # secret: str # Only expose if absolutely necessary, perhaps via a specific endpoint
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True
        # from_attributes = True # Pydantic v2

class WebhookSubscriptionReadWithSecret(WebhookSubscriptionRead):
    """A specific model to include the secret, use with caution."""
    secret: str # The generated signing secret 