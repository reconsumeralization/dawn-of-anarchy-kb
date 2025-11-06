import logging
from uuid import UUID, uuid4
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, validator
from enum import Enum

logger = logging.getLogger(__name__)

class PaymentIntentStatus(str, Enum):
    REQUIRES_PAYMENT_METHOD = "requires_payment_method"
    REQUIRES_CONFIRMATION = "requires_confirmation"
    REQUIRES_ACTION = "requires_action"
    PROCESSING = "processing"
    REQUIRES_CAPTURE = "requires_capture"
    CANCELED = "canceled"
    SUCCEEDED = "succeeded"
    FAILED = "failed" # Custom status combining gateway failures

class PaymentTransactionType(str, Enum):
    INTENT_CREATED = "intent_created"
    INTENT_FAILED = "intent_failed"
    CHARGE = "charge"
    REFUND = "refund"
    DISPUTE = "dispute"
    PAYOUT = "payout"
    ADJUSTMENT = "adjustment"
    GATEWAY_EVENT = "gateway_event" # Generic for other webhook events

class PaymentIntentBase(BaseModel):
    tenant_id: UUID
    amount: int # In smallest currency unit (e.g., cents)
    currency: str = Field(..., min_length=3, max_length=3, description="ISO currency code")
    gateway: str # e.g., 'stripe', 'paypal'
    gateway_intent_id: str = Field(..., index=True)
    gateway_customer_id: Optional[str] = Field(None, index=True)
    status: PaymentIntentStatus
    metadata: Optional[Dict[str, Any]] = None

    @validator('currency')
    def currency_to_lowercase(cls, v):
        return v.lower()

class PaymentIntentCreate(PaymentIntentBase):
    # Fields required at creation
    pass

class PaymentIntentUpdate(BaseModel):
    # Fields that can be updated via webhooks or API calls
    status: Optional[PaymentIntentStatus] = None
    gateway_charge_id: Optional[str] = None # Associated charge ID upon success
    last_payment_error: Optional[Dict[str, Any]] = None # Store gateway error details
    metadata: Optional[Dict[str, Any]] = None
    # Do not allow changing amount, currency, tenant, gateway after creation typically

class PaymentIntentRead(PaymentIntentBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    gateway_charge_id: Optional[str] = None
    last_payment_error: Optional[Dict[str, Any]] = None

    class Config:
        orm_mode = True # For SQLAlchemy compatibility if used
        # Pydantic V2 uses model_config
        # from_attributes = True 

class TransactionLogBase(BaseModel):
    tenant_id: UUID
    payment_intent_id: Optional[UUID] = Field(None, index=True) # Link to our intent record
    gateway: str
    gateway_event_id: Optional[str] = Field(None, index=True) # e.g., Stripe Event ID evt_xxx
    gateway_transaction_id: Optional[str] = Field(None, index=True) # e.g., Charge ch_xxx, Refund re_xxx, etc.
    transaction_type: PaymentTransactionType
    amount: Optional[int] = None # Amount associated with this event (e.g., refund amount)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    status: str # Can be gateway-specific status for this event
    raw_event_data: Optional[Dict[str, Any]] = None # Store the raw webhook payload or API response
    notes: Optional[str] = None # Internal notes

class TransactionLogCreate(TransactionLogBase):
    pass

class TransactionLogRead(TransactionLogBase):
    id: UUID
    created_at: datetime

    class Config:
        orm_mode = True
        # from_attributes = True 