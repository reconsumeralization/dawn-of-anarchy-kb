from pydantic import BaseModel, Field
from uuid import UUID, uuid4
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from src.events.types import EventType

# Defines the structure of the payload sent to subscriber endpoints

class WebhookPayload(BaseModel):
    event_id: UUID = Field(default_factory=uuid4, description="Unique identifier for this specific event occurrence.")
    event_type: EventType = Field(..., description="The type of event that occurred.")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp when the event was generated (UTC).")
    tenant_id: UUID = Field(..., description="The tenant associated with this event.")
    # The actual data payload specific to the event type
    data: Dict[str, Any] = Field(..., description="Payload data specific to the event type.")
    # Optional: API version if your payloads might change over time
    api_version: Optional[str] = Field(None, description="API version associated with this payload structure.")

    class Config:
        # Example data for documentation generation
        schema_extra = {
            "example": {
                "event_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "event_type": "product.created",
                "timestamp": "2023-10-27T12:00:00Z",
                "tenant_id": "t1e2n3a4-n5t6-7890-1234-567890tenant",
                "data": {
                    "id": "p1r2o3d4-u5c6-7890-1234-567890product",
                    "name": "New Widget",
                    "sku": "WIDGET-001",
                    "price": 19.99,
                    "is_active": True
                },
                "api_version": "2024-01-15"
            }
        }
        # Pydantic v2 uses model_config
        # json_schema_extra = { ... } 