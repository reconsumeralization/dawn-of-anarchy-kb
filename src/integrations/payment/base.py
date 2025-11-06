import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, Tuple, List
from uuid import UUID
from fastapi import Request

# Assume models are defined elsewhere
# from src.models.payment import PaymentIntentCreate, PaymentIntentUpdate, RefundDetails
# from src.models.tenant import TenantPaymentConfig # Hypothetical model for config

logger = logging.getLogger(__name__)

class GatewayConfigError(Exception):
    """Custom exception for gateway configuration issues."""
    pass

class PaymentProcessingError(Exception):
    """Custom exception for payment processing failures."""
    pass

class WebhookProcessingError(Exception):
    """Custom exception for webhook verification or processing errors."""
    pass

class PaymentGatewayBase(ABC):
    """Abstract Base Class for Payment Gateway Integrations."""

    gateway_name: str = "AbstractGateway"

    @abstractmethod
    async def get_config(self, tenant_id: UUID) -> Dict[str, Any]:
        """
        Retrieves gateway-specific configuration for a given tenant.
        This should fetch API keys, webhook secrets, etc.
        Should raise GatewayConfigError if config is missing or invalid.
        
        Args:
            tenant_id: The tenant ID to fetch configuration for.
            
        Returns:
            A dictionary containing configuration keys needed by this gateway.
            
        Raises:
            GatewayConfigError: If configuration cannot be found or is invalid.
        """
        pass

    @abstractmethod
    async def create_payment_intent(self, tenant_id: UUID, amount: int, currency: str, metadata: Optional[Dict[str, Any]] = None, customer_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Creates a payment intent with the gateway.

        Args:
            tenant_id: The tenant initiating the payment.
            amount: Amount in the smallest currency unit (e.g., cents).
            currency: ISO currency code (e.g., "usd", "eur").
            metadata: Optional metadata to associate with the payment.
            customer_id: Optional gateway-specific customer identifier.

        Returns:
            A dictionary containing gateway response details, including at least
            a 'client_secret' (if applicable) and a gateway 'intent_id'.
            Example: {"intent_id": "pi_xxx", "client_secret": "pi_xxx_secret_xxx", "status": "requires_payment_method"}

        Raises:
            GatewayConfigError: If tenant configuration is missing/invalid.
            PaymentProcessingError: If the gateway API call fails.
        """
        pass

    @abstractmethod
    async def capture_payment(self, tenant_id: UUID, intent_id: str) -> Dict[str, Any]:
        """
        Captures a previously authorized payment intent (if applicable).
        Some gateways capture automatically upon confirmation.

        Args:
            tenant_id: The tenant context.
            intent_id: The gateway's payment intent ID.

        Returns:
            A dictionary representing the updated state of the payment intent.
            Example: {"intent_id": "pi_xxx", "status": "succeeded", "charge_id": "ch_xxx"}

        Raises:
            GatewayConfigError: If tenant configuration is missing/invalid.
            PaymentProcessingError: If the gateway API call fails or payment cannot be captured.
        """
        pass

    @abstractmethod
    async def refund_payment(self, tenant_id: UUID, charge_id: str, amount: Optional[int] = None, reason: Optional[str] = None) -> Dict[str, Any]:
        """
        Refunds a previously captured payment.

        Args:
            tenant_id: The tenant context.
            charge_id: The gateway's charge or transaction ID to refund.
            amount: Amount to refund in smallest unit (optional, defaults to full amount).
            reason: Optional reason for the refund.

        Returns:
            A dictionary representing the refund details.
            Example: {"refund_id": "re_xxx", "status": "succeeded", "amount_refunded": 5000}

        Raises:
            GatewayConfigError: If tenant configuration is missing/invalid.
            PaymentProcessingError: If the refund fails.
        """
        pass

    @abstractmethod
    async def handle_webhook(self, request: Request, tenant_id: Optional[UUID] = None) -> Tuple[str, Dict[str, Any]]:
        """
        Processes an incoming webhook notification from the gateway.
        Must verify the webhook signature using tenant-specific secrets.
        If tenant_id is not directly available (e.g., global webhook endpoint),
        the implementation might need to extract it from the event payload if possible,
        or rely on routing/middleware to provide it.

        Args:
            request: The raw FastAPI request object containing headers and body.
            tenant_id: The tenant context if available, otherwise needs resolving.

        Returns:
            A tuple containing: (event_type: str, event_data: dict).
            The event_type should be a normalized type (e.g., 'payment.succeeded',
            'payment.failed', 'refund.processed').

        Raises:
            WebhookProcessingError: If signature verification fails or payload is invalid.
            GatewayConfigError: If tenant config needed for verification is missing.
        """
        pass

    @abstractmethod
    async def get_payment_methods(self, tenant_id: UUID, customer_id: str) -> List[Dict[str, Any]]:
        """
        Retrieves saved payment methods for a customer.
        
        Args:
            tenant_id: The tenant context.
            customer_id: The gateway's customer ID.
            
        Returns:
            A list of dictionaries representing payment methods.
            
        Raises:
            GatewayConfigError: If tenant configuration is missing/invalid.
            PaymentProcessingError: If the gateway API call fails.
        """
        pass
    
    @abstractmethod
    async def delete_payment_method(self, tenant_id: UUID, payment_method_id: str) -> Dict[str, Any]:
        """
        Deletes a saved payment method.
        
        Args:
            tenant_id: The tenant context.
            payment_method_id: The gateway's payment method ID.
            
        Returns:
            A dictionary with the operation result.
            
        Raises:
            GatewayConfigError: If tenant configuration is missing/invalid.
            PaymentProcessingError: If the gateway API call fails.
        """
        pass 