import logging
from typing import Dict, Any, Optional, Tuple
from uuid import UUID
import stripe # Assuming stripe python library is installed
from fastapi import Request

from .base import PaymentGatewayBase, GatewayConfigError, PaymentProcessingError, WebhookProcessingError
from config.settings import settings # For default keys

# Hypothetical function to get tenant-specific config (replace with actual implementation)
async def get_tenant_payment_config(tenant_id: UUID, gateway_name: str) -> Optional[Dict[str, Any]]:
    logger.warning(f"[MOCK] Fetching payment config for tenant {tenant_id}, gateway {gateway_name}")
    # In a real app, this would query a secure store (e.g., Vault, KMS, encrypted DB fields)
    # based on tenant_id and gateway_name.
    # Example: Query TenantConfiguration table where tenant_id = :tenant_id and gateway = 'stripe'
    # Return format example: {"api_key": "sk_test_tenant_xxx", "webhook_secret": "whsec_tenant_xxx"}
    if str(tenant_id).startswith("1111"): # Simulate tenant with specific config
        return {
            "api_key": "sk_test_tenant_1111",
            "webhook_secret": "whsec_tenant_1111"
        }
    elif str(tenant_id).startswith("0000"): # Simulate tenant using defaults
         return None # Indicate to use defaults
    else: # Simulate tenant with no config
        return None # Or raise an error if default shouldn't be used

logger = logging.getLogger(__name__)

class StripeGateway(PaymentGatewayBase):
    """Stripe Payment Gateway Implementation."""

    gateway_name: str = "stripe"

    async def get_config(self, tenant_id: UUID) -> Dict[str, Any]:
        """Retrieves Stripe API keys and webhook secrets for the tenant."""
        tenant_config = await get_tenant_payment_config(tenant_id, self.gateway_name)

        if tenant_config and tenant_config.get("api_key"):
            api_key = tenant_config["api_key"]
            webhook_secret = tenant_config.get("webhook_secret")
            logger.info(f"Using tenant-specific Stripe config for tenant {tenant_id}")
        elif settings.external_apis.stripe_default_secret_key:
            api_key = settings.external_apis.stripe_default_secret_key
            webhook_secret = settings.external_apis.stripe_default_webhook_secret # Assuming a default webhook secret field exists
            logger.info(f"Using default Stripe config for tenant {tenant_id}")
        else:
            logger.error(f"Stripe configuration not found for tenant {tenant_id} and no defaults set.")
            raise GatewayConfigError(f"Stripe configuration missing for tenant {tenant_id}.")

        if not webhook_secret:
            # Decide if webhook secret is strictly required. Log warning if missing but proceed, or raise error.
            logger.warning(f"Stripe webhook secret is missing for tenant {tenant_id} (using API key: {api_key[:7]}...)")

        return {"api_key": api_key, "webhook_secret": webhook_secret}

    async def create_payment_intent(self, tenant_id: UUID, amount: int, currency: str, metadata: Optional[Dict[str, Any]] = None, customer_id: Optional[str] = None) -> Dict[str, Any]:
        """Creates a Stripe PaymentIntent."""
        config = await self.get_config(tenant_id)
        stripe.api_key = config['api_key']

        intent_params = {
            "amount": amount,
            "currency": currency.lower(),
            "automatic_payment_methods": {"enabled": True},
            "metadata": metadata or {},
        }
        if customer_id:
            intent_params["customer"] = customer_id
        
        # Add tenant_id to metadata automatically for tracking/reconciliation
        intent_params["metadata"]["tenant_id"] = str(tenant_id)

        try:
            logger.debug(f"Creating Stripe PaymentIntent: Amount={amount} {currency}, Tenant={tenant_id}, Customer={customer_id}")
            payment_intent = await stripe.PaymentIntent.create(**intent_params)
            logger.info(f"Stripe PaymentIntent created: {payment_intent.id} for tenant {tenant_id}")
            return {
                "intent_id": payment_intent.id,
                "client_secret": payment_intent.client_secret,
                "status": payment_intent.status,
                "raw_response": payment_intent.to_dict() # Optional: store raw response
            }
        except stripe.error.StripeError as e:
            logger.error(f"Stripe API error creating PaymentIntent for tenant {tenant_id}: {e}", exc_info=True)
            raise PaymentProcessingError(f"Stripe error: {e}")
        except Exception as e:
            logger.exception(f"Unexpected error creating Stripe PaymentIntent for tenant {tenant_id}")
            raise PaymentProcessingError(f"Unexpected error: {e}")

    async def capture_payment(self, tenant_id: UUID, intent_id: str) -> Dict[str, Any]:
        """Captures a Stripe PaymentIntent (if not auto-captured)."""
        config = await self.get_config(tenant_id)
        stripe.api_key = config['api_key']
        try:
            logger.info(f"Attempting to capture Stripe PaymentIntent: {intent_id} for tenant {tenant_id}")
            # Note: Many Stripe flows capture automatically upon confirmation on the client-side.
            # Explicit capture is less common for newer integrations but might be needed for manual auth/capture flows.
            # This example retrieves the intent; actual capture might involve intent.capture()
            intent = await stripe.PaymentIntent.retrieve(intent_id)
            if intent.status == 'requires_capture':
                 captured_intent = await intent.capture()
                 logger.info(f"Stripe PaymentIntent captured: {captured_intent.id}")
                 return {"intent_id": captured_intent.id, "status": captured_intent.status, "charge_id": captured_intent.latest_charge}
            else:
                 logger.warning(f"Stripe PaymentIntent {intent_id} not in 'requires_capture' state (current: {intent.status}). No capture performed.")
                 # Return current state
                 charge = intent.latest_charge if hasattr(intent, 'latest_charge') else None
                 return {"intent_id": intent.id, "status": intent.status, "charge_id": charge}

        except stripe.error.StripeError as e:
            logger.error(f"Stripe API error capturing/retrieving PaymentIntent {intent_id} for tenant {tenant_id}: {e}", exc_info=True)
            raise PaymentProcessingError(f"Stripe error: {e}")
        except Exception as e:
            logger.exception(f"Unexpected error with Stripe PaymentIntent {intent_id} for tenant {tenant_id}")
            raise PaymentProcessingError(f"Unexpected error: {e}")

    async def refund_payment(self, tenant_id: UUID, charge_id: str, amount: Optional[int] = None, reason: Optional[str] = None) -> Dict[str, Any]:
        """Creates a Stripe Refund."""
        config = await self.get_config(tenant_id)
        stripe.api_key = config['api_key']
        refund_params = {"charge": charge_id}
        if amount:
            refund_params["amount"] = amount
        if reason:
            refund_params["reason"] = reason # e.g., "requested_by_customer", "duplicate", "fraudulent"

        try:
            logger.info(f"Creating Stripe Refund for charge {charge_id}, amount {amount} for tenant {tenant_id}")
            refund = await stripe.Refund.create(**refund_params)
            logger.info(f"Stripe Refund created: {refund.id} for charge {charge_id}")
            return {
                "refund_id": refund.id,
                "status": refund.status,
                "amount_refunded": refund.amount,
                "raw_response": refund.to_dict()
            }
        except stripe.error.StripeError as e:
            logger.error(f"Stripe API error creating Refund for charge {charge_id} tenant {tenant_id}: {e}", exc_info=True)
            raise PaymentProcessingError(f"Stripe error: {e}")
        except Exception as e:
            logger.exception(f"Unexpected error creating Stripe Refund for charge {charge_id} tenant {tenant_id}")
            raise PaymentProcessingError(f"Unexpected error: {e}")

    async def handle_webhook(self, request: Request, tenant_id: Optional[UUID] = None) -> Tuple[str, Dict[str, Any]]:
        """Handles incoming Stripe webhooks, verifies signature."""
        payload = await request.body()
        sig_header = request.headers.get('stripe-signature')

        # Get tenant_id if not provided. This is complex. 
        # Option 1: Assume middleware provides it.
        # Option 2: Peek into payload *before* verification (less secure) if tenant_id is in metadata.
        # Option 3: Have tenant-specific webhook endpoints (preferred if feasible).
        # For this example, we assume tenant_id MUST be provided or resolved beforehand.
        
        if tenant_id is None:
             # Attempt to resolve tenant_id from payload metadata IF necessary and designed for.
             # This requires parsing JSON before verification, which carries risks.
             # For now, demand tenant_id is resolved *before* calling this.
             logger.error("Tenant ID is required to verify Stripe webhook signature.")
             raise GatewayConfigError("Tenant ID missing for webhook verification.")
        
        config = await self.get_config(tenant_id)
        webhook_secret = config.get('webhook_secret')

        if not webhook_secret:
            logger.error(f"Stripe webhook secret not configured for tenant {tenant_id}. Cannot verify webhook.")
            raise GatewayConfigError(f"Webhook secret missing for tenant {tenant_id}.")

        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, webhook_secret
            )
            logger.info(f"Stripe webhook event verified and received: {event.type} (ID: {event.id}) for tenant {tenant_id}")

            # Normalize event type (optional but recommended)
            # Example normalization:
            event_map = {
                "payment_intent.succeeded": "payment.succeeded",
                "payment_intent.payment_failed": "payment.failed",
                "charge.refunded": "refund.processed",
                # Add other relevant Stripe events and their normalized names
            }
            normalized_type = event_map.get(event.type, event.type) # Default to original type if not mapped

            return normalized_type, event.data.object # Return the event data object

        except ValueError as e:
            # Invalid payload
            logger.error(f"Invalid Stripe webhook payload for tenant {tenant_id}: {e}", exc_info=True)
            raise WebhookProcessingError(f"Invalid payload: {e}")
        except stripe.error.SignatureVerificationError as e:
            # Invalid signature
            logger.error(f"Invalid Stripe webhook signature for tenant {tenant_id}: {e}", exc_info=True)
            raise WebhookProcessingError(f"Invalid signature: {e}")
        except Exception as e:
            logger.exception(f"Unexpected error processing Stripe webhook for tenant {tenant_id}")
            raise WebhookProcessingError(f"Unexpected webhook processing error: {e}")

# Placeholder for default webhook secret in settings if needed
# Ensure ExternalAPISettings in settings.py includes:
# stripe_default_webhook_secret: Optional[str] = Field(None, env="STRIPE_DEFAULT_WEBHOOK_SECRET") 