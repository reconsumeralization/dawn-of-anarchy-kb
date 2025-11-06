import logging
from uuid import UUID, uuid4
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, IPvAnyAddress
from enum import Enum

from src.audit.events import AuditEventType # Import event types

logger = logging.getLogger(__name__)

class AuditLogStatus(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    PENDING = "pending" # For async operations if needed

class AuditLogEntryBase(BaseModel):
    # Context
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp of the event in UTC.")
    tenant_id: Optional[UUID] = Field(None, description="Tenant associated with the event, if applicable.")
    user_id: Optional[UUID] = Field(None, description="User performing the action, if applicable.")
    actor_info: Optional[str] = Field(None, description="Identifier for the actor (e.g., user email, system process name, API key prefix).")
    source_ip: Optional[IPvAnyAddress] = Field(None, description="Source IP address of the request.")
    trace_id: Optional[str] = Field(None, description="Correlation ID for tracing requests across services.") # e.g., OpenTelemetry trace ID
    
    # Event Details
    event_type: AuditEventType = Field(..., description="The type of event that occurred.")
    status: AuditLogStatus = Field(..., description="Outcome of the event (Success/Failure).")
    
    # Resource Details (Optional)
    target_resource_type: Optional[str] = Field(None, description="Type of the resource being acted upon (e.g., 'Product', 'User', 'ApiKey').")
    target_resource_id: Optional[str] = Field(None, description="Identifier of the resource being acted upon.") # Use string for flexibility
    
    # Change Details (Optional & Potentially Large - Use with caution)
    # Store as JSON(B) in DB
    old_value: Optional[Dict[str, Any]] = Field(None, description="Representation of the resource state before the change (for updates/deletes).")
    new_value: Optional[Dict[str, Any]] = Field(None, description="Representation of the resource state after the change (for creates/updates).")
    
    # Additional Context
    details: Optional[str] = Field(None, description="Additional free-text details or context about the event.")
    failure_reason: Optional[str] = Field(None, description="Reason for failure, if status is FAILURE.")

class AuditLogEntryCreate(AuditLogEntryBase):
    # Model used for creating new log entries
    pass

class AuditLogEntryRead(AuditLogEntryBase):
    id: UUID # Assuming DB generates UUID PK
    # Keep timestamp as it is crucial for reading

    class Config:
        orm_mode = True
        # from_attributes = True # Pydantic v2

# Example on how to capture old/new values selectively:
# def capture_changes(old_model: BaseModel, new_model: BaseModel, fields_to_log: List[str]) -> Tuple[Dict, Dict]:
#     old_dict = old_model.dict(include=set(fields_to_log)) if old_model else {}
#     new_dict = new_model.dict(include=set(fields_to_log)) if new_model else {}
#     # Filter out unchanged values if desired to reduce log size
#     old_filtered = {k: v for k, v in old_dict.items() if old_dict.get(k) != new_dict.get(k)}
#     new_filtered = {k: v for k, v in new_dict.items() if old_dict.get(k) != new_dict.get(k)}
#     return old_filtered, new_filtered 