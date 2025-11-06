import logging
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response, BackgroundTasks
from typing import Dict, Any

# --- Dependencies & Models ---
# from src.models.payment import PaymentIntentCreateBody, PaymentIntentRead, TransactionLogCreate
# from src.models.auth import UserIdentity # Or your principal model
# from src.dependencies import get_current_active_user, get_payment_gateway # Factory/dependency to get gateway instance
# from src.integrations.payment.base import PaymentGatewayBase, GatewayConfigError, PaymentProcessingError, WebhookProcessingError
# from src.services import payment_service # Service to handle DB operations for payments

# --- Mock Dependencies --- (Remove in actual implementation)
class UserIdentity: tenant_id: UUID = UUID("00000000-0000-0000-0000-000000000000")
def get_current_active_user(): return UserIdentity()
class PaymentIntentRead(BaseModel): id: UUID; status: str; client_secret: Optional[str] = None
class PaymentIntentCreateBody(BaseModel): amount: int; currency: str; payment_method_types: list[str] = ['card'] # Example field
class PaymentGatewayBase:
    async def create_payment_intent(self, *args, **kwargs) -> Dict[str, Any]: return {"intent_id": "pi_mock_xxx", "client_secret": "pi_mock_xxx_secret_xxx", "status": "requires_payment_method"}
    async def handle_webhook(self, *args, **kwargs) -> Tuple[str, Dict[str, Any]]: return ("payment.succeeded", {"id": "evt_mock_xxx", "data": {"object": {"id": "pi_mock_xxx"}}})
class MockPaymentService:
    async def store_intent(self, *args, **kwargs): pass
    async def update_intent_from_webhook(self, *args, **kwargs): pass
    async def log_transaction(self, *args, **kwargs): pass
from pydantic import BaseModel # Add BaseModel for mock models
from typing import Tuple # Add Tuple for mock gateway return
# --- End Mock Dependencies ---

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/payments",
    tags=["Payments"],
    # dependencies=[Depends(get_current_active_user)] # Secure all payment endpoints
)

def get_payment_gateway(gateway_name: str = "stripe") -> PaymentGatewayBase:
    """ Dependency to get an instance of the specified payment gateway. """
    # In a real app, this could be a factory based on config/tenant settings
    logger.debug(f"Providing payment gateway instance for: {gateway_name}")
    # For now, hardcode Stripe
    from src.integrations.payment.stripe import StripeGateway # Import here to avoid circular deps
    if gateway_name == "stripe":
        return StripeGateway()
    else:
        raise HTTPException(status_code=501, detail=f"Gateway '{gateway_name}' not implemented.")

payment_service = MockPaymentService() # Mock service instance

@router.post("/intents", response_model=PaymentIntentRead)
async def create_payment_intent_endpoint(
    intent_body: PaymentIntentCreateBody, # Define a Pydantic model for the request body
    background_tasks: BackgroundTasks,
    current_user: UserIdentity = Depends(get_current_active_user),
    gateway: PaymentGatewayBase = Depends(get_payment_gateway) # Get default gateway (Stripe)
    # db: Session = Depends(get_db) # If service needs it
):
    """Initiate a payment intent with the specified gateway."""
    tenant_id = current_user.tenant_id
    logger.info(f"Creating payment intent for tenant {tenant_id} via {gateway.gateway_name}")

    try:
        # 1. Call the gateway integration to create the intent
        gateway_response = await gateway.create_payment_intent(
            tenant_id=tenant_id,
            amount=intent_body.amount,
            currency=intent_body.currency,
            # Add metadata, customer_id from intent_body if needed
            metadata={"order_id": "mock_order_123"} # Example metadata
        )

        # 2. Store the initial intent state in our database (background?)
        # This decouples API response from DB write latency
        background_tasks.add_task(
            payment_service.store_intent,
            tenant_id=tenant_id,
            gateway=gateway.gateway_name,
            gateway_intent_id=gateway_response["intent_id"],
            amount=intent_body.amount,
            currency=intent_body.currency,
            status=gateway_response["status"],
            metadata=gateway_response.get("metadata", {})
            # Add other relevant fields
        )
        
        # 3. Return key details to the client (like client_secret for Stripe)
        return PaymentIntentRead(
            id=uuid4(), # This ID is temporary, real one comes from DB save
            status=gateway_response["status"],
            client_secret=gateway_response.get("client_secret")
            # Add other necessary fields for the client
        )

    except GatewayConfigError as e:
        logger.error(f"Payment gateway configuration error for tenant {tenant_id}: {e}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Payment provider configuration error.")
    except PaymentProcessingError as e:
        logger.error(f"Payment processing error for tenant {tenant_id}: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Payment failed: {e}")
    except Exception as e:
        logger.exception(f"Unexpected error creating payment intent for tenant {tenant_id}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to initiate payment.")


# Define a mapping for different gateway webhooks if using a single endpoint
WEBHOOK_HANDLERS = {
    "stripe": get_payment_gateway("stripe") # Pre-init or get dynamically
    # "paypal": get_payment_gateway("paypal")
}

@router.post("/webhooks/{gateway_name}", include_in_schema=False)
async def handle_gateway_webhook(
    request: Request, # Raw request needed for signature verification
    gateway_name: str, # Get gateway from path
    background_tasks: BackgroundTasks,
    # tenant_id: Optional[UUID] = Depends(resolve_tenant_from_webhook_or_header) # Complex: Need a robust way to get tenant context if possible
):
    """Handle incoming webhooks from payment gateways."""
    logger.info(f"Received webhook for gateway: {gateway_name}")
    
    gateway = WEBHOOK_HANDLERS.get(gateway_name)
    if not gateway:
        logger.error(f"No webhook handler configured for gateway: {gateway_name}")
        return Response(status_code=status.HTTP_404_NOT_FOUND)

    # --- Tenant Resolution (CRITICAL & COMPLEX) ---
    # How do we know which tenant's webhook secret to use?
    # 1. Tenant-specific endpoint URLs (e.g., /webhooks/stripe/{tenant_id})
    # 2. Tenant identifier in webhook payload metadata (if gateway supports & configured)
    # 3. A default/shared secret (less secure, only if gateway doesn't support per-endpoint secrets)
    # This example *assumes* tenant_id can be resolved somehow. 
    # Forcing a mock tenant for demonstration; THIS IS NOT PRODUCTION READY.
    mock_tenant_id = UUID("11111111-1111-1111-1111-111111111111") # MOCK - REPLACE WITH ACTUAL RESOLUTION
    logger.warning(f"Using MOCK tenant ID {mock_tenant_id} for webhook processing.")
    # --- End Tenant Resolution Section ---

    try:
        # 1. Verify signature and parse event using the specific gateway handler
        # Pass resolved tenant_id here for signature verification
        event_type, event_data = await gateway.handle_webhook(request=request, tenant_id=mock_tenant_id)
        gateway_event_id = event_data.get('id') # e.g., Stripe Event ID
        
        logger.info(f"Webhook event '{event_type}' (ID: {gateway_event_id}) processed successfully for tenant {mock_tenant_id}")

        # 2. Log the raw event for auditing
        background_tasks.add_task(
            payment_service.log_transaction,
            tenant_id=mock_tenant_id,
            gateway=gateway_name,
            gateway_event_id=gateway_event_id,
            # Determine transaction_id based on event type/data (e.g., charge id, refund id)
            gateway_transaction_id=event_data.get('charge') or event_data.get('payment_intent'), 
            transaction_type="gateway_event", # Or more specific based on event_type
            amount=event_data.get('amount'),
            currency=event_data.get('currency'),
            status=event_type, # Use normalized type or gateway status
            raw_event_data=event_data
        )

        # 3. Update internal payment/order status based on the event (critical logic)
        # This should likely happen in the payment_service based on event_type
        background_tasks.add_task(
            payment_service.update_intent_from_webhook, 
            tenant_id=mock_tenant_id,
            event_type=event_type, 
            event_data=event_data
        )
        
        # 4. Respond to the gateway quickly (usually 200 OK)
        return Response(status_code=status.HTTP_200_OK)

    except (WebhookProcessingError, GatewayConfigError) as e:
        # Errors during verification or finding config - return 400 to gateway
        logger.error(f"Webhook handling error for gateway {gateway_name}, tenant {mock_tenant_id}: {e}")
        # Avoid returning detailed internal errors to the gateway sender
        return Response(content=f"Webhook Error: {type(e).__name__}", status_code=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        # Unexpected errors - log but return 500. Gateway might retry.
        logger.exception(f"Unexpected error handling {gateway_name} webhook for tenant {mock_tenant_id}")
        return Response(content="Internal Server Error", status_code=status.HTTP_500_INTERNAL_SERVER_ERROR) 