import logging
from uuid import UUID, uuid4
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

from src.events.types import EventType # Import event types if needed elsewhere

logger = logging.getLogger(__name__)

class WebhookDeliveryStatus(str, Enum):
    PENDING = "pending"       # Scheduled for delivery
    DELIVERED = "delivered"     # Successfully delivered (e.g., 2xx response)
    FAILED = "failed"         # Permanently failed after retries
    RETRYING = "retrying"       # Temporarily failed, will retry

class WebhookDeliveryLogBase(BaseModel):
    tenant_id: UUID
    subscription_id: UUID = Field(..., index=True)
    event_id: UUID = Field(..., index=True, description="Unique ID for the specific event occurrence.")
    event_type: EventType
    delivery_attempt: int = Field(..., gt=0, description="The attempt number (1-based).")
    status_code: Optional[int] = Field(None, description="HTTP status code received from subscriber.")
    response_body: Optional[str] = Field(None, description="Partial response body for debugging.")
    error_message: Optional[str] = Field(None, description="Error message if delivery failed.")
    status: WebhookDeliveryStatus = Field(..., description="Status of this delivery attempt.")
    scheduled_at: datetime = Field(..., description="Timestamp when this attempt was scheduled/made.")
    completed_at: Optional[datetime] = Field(None, description="Timestamp when delivery succeeded or failed permanently.")

class WebhookDeliveryLogCreate(WebhookDeliveryLogBase):
    # Status will typically be PENDING or RETRYING on creation for a delivery task
    pass

class WebhookDeliveryLogRead(WebhookDeliveryLogBase):
    id: UUID

    class Config:
        orm_mode = True
        # from_attributes = True # Pydantic v2 