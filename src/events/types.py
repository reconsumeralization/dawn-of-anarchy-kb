"""
Event type definitions for the webhook system.

This module contains enums defining all possible event types that can be
emitted and subscribed to in the system. Events are organized by domain
and follow a consistent naming pattern of {domain}.{action}.
"""

from enum import Enum, auto
from typing import Dict, List, Optional, Set


class EventDomain(str, Enum):
    """Domain categories for events"""
    PRODUCT = "product"
    ORDER = "order"
    CUSTOMER = "customer"
    PAYMENT = "payment"
    INVENTORY = "inventory"
    SHIPPING = "shipping"
    WEBHOOK = "webhook"
    SYSTEM = "system"
    AUTH = "auth"
    TENANT = "tenant"


class WebhookEventType(str, Enum):
    """
    All possible webhook event types that can be emitted.
    
    Format: {domain}.{action} where:
    - domain: The business domain the event belongs to
    - action: The specific event that occurred
    
    When adding new event types, follow this pattern and
    ensure comprehensive descriptions to aid developers.
    """
    # Product events
    PRODUCT_CREATED = "product.created"
    PRODUCT_UPDATED = "product.updated"
    PRODUCT_DELETED = "product.deleted"
    PRODUCT_PRICE_CHANGED = "product.price_changed"
    PRODUCT_INVENTORY_CHANGED = "product.inventory_changed"
    
    # Order events
    ORDER_CREATED = "order.created"
    ORDER_UPDATED = "order.updated"
    ORDER_FULFILLED = "order.fulfilled"
    ORDER_PAID = "order.paid"
    ORDER_CANCELED = "order.canceled"
    ORDER_REFUNDED = "order.refunded"
    ORDER_ITEM_ADDED = "order.item_added"
    ORDER_ITEM_REMOVED = "order.item_removed"
    
    # Customer events
    CUSTOMER_CREATED = "customer.created"
    CUSTOMER_UPDATED = "customer.updated"
    CUSTOMER_DELETED = "customer.deleted"
    
    # Payment events
    PAYMENT_CREATED = "payment.created"
    PAYMENT_SUCCEEDED = "payment.succeeded"
    PAYMENT_FAILED = "payment.failed"
    PAYMENT_REFUNDED = "payment.refunded"
    PAYMENT_DISPUTED = "payment.disputed"
    
    # Inventory events
    INVENTORY_ALLOCATED = "inventory.allocated"
    INVENTORY_RELEASED = "inventory.released"
    INVENTORY_ADJUSTED = "inventory.adjusted"
    INVENTORY_LOW = "inventory.low"
    
    # Shipping events
    SHIPMENT_CREATED = "shipping.created"
    SHIPMENT_UPDATED = "shipping.updated"
    SHIPMENT_DELIVERED = "shipping.delivered"
    SHIPMENT_DELAYED = "shipping.delayed"
    
    # Webhook events (meta events about the webhook system itself)
    WEBHOOK_CREATED = "webhook.created"
    WEBHOOK_UPDATED = "webhook.updated"
    WEBHOOK_DELETED = "webhook.deleted"
    WEBHOOK_DISABLED = "webhook.disabled"
    WEBHOOK_DELIVERY_FAILED = "webhook.delivery_failed"
    
    # System events
    SYSTEM_ALERT = "system.alert"
    SYSTEM_MAINTENANCE = "system.maintenance"
    
    # Auth events
    AUTH_USER_REGISTERED = "auth.user_registered"
    AUTH_USER_LOGGED_IN = "auth.user_logged_in"
    AUTH_API_KEY_CREATED = "auth.api_key_created"
    AUTH_API_KEY_REVOKED = "auth.api_key_revoked"
    
    # Tenant events
    TENANT_CREATED = "tenant.created"
    TENANT_UPDATED = "tenant.updated"
    TENANT_SUSPENDED = "tenant.suspended"
    TENANT_ACTIVATED = "tenant.activated"


# Grouping of events by domain for easier filtering/subscription
EVENTS_BY_DOMAIN: Dict[EventDomain, List[WebhookEventType]] = {
    EventDomain.PRODUCT: [
        WebhookEventType.PRODUCT_CREATED,
        WebhookEventType.PRODUCT_UPDATED,
        WebhookEventType.PRODUCT_DELETED,
        WebhookEventType.PRODUCT_PRICE_CHANGED,
        WebhookEventType.PRODUCT_INVENTORY_CHANGED,
    ],
    EventDomain.ORDER: [
        WebhookEventType.ORDER_CREATED,
        WebhookEventType.ORDER_UPDATED,
        WebhookEventType.ORDER_FULFILLED,
        WebhookEventType.ORDER_PAID,
        WebhookEventType.ORDER_CANCELED,
        WebhookEventType.ORDER_REFUNDED,
        WebhookEventType.ORDER_ITEM_ADDED,
        WebhookEventType.ORDER_ITEM_REMOVED,
    ],
    EventDomain.CUSTOMER: [
        WebhookEventType.CUSTOMER_CREATED,
        WebhookEventType.CUSTOMER_UPDATED,
        WebhookEventType.CUSTOMER_DELETED,
    ],
    EventDomain.PAYMENT: [
        WebhookEventType.PAYMENT_CREATED,
        WebhookEventType.PAYMENT_SUCCEEDED,
        WebhookEventType.PAYMENT_FAILED,
        WebhookEventType.PAYMENT_REFUNDED,
        WebhookEventType.PAYMENT_DISPUTED,
    ],
    EventDomain.INVENTORY: [
        WebhookEventType.INVENTORY_ALLOCATED,
        WebhookEventType.INVENTORY_RELEASED,
        WebhookEventType.INVENTORY_ADJUSTED,
        WebhookEventType.INVENTORY_LOW,
    ],
    EventDomain.SHIPPING: [
        WebhookEventType.SHIPMENT_CREATED,
        WebhookEventType.SHIPMENT_UPDATED,
        WebhookEventType.SHIPMENT_DELIVERED,
        WebhookEventType.SHIPMENT_DELAYED,
    ],
    EventDomain.WEBHOOK: [
        WebhookEventType.WEBHOOK_CREATED,
        WebhookEventType.WEBHOOK_UPDATED,
        WebhookEventType.WEBHOOK_DELETED,
        WebhookEventType.WEBHOOK_DISABLED,
        WebhookEventType.WEBHOOK_DELIVERY_FAILED,
    ],
    EventDomain.SYSTEM: [
        WebhookEventType.SYSTEM_ALERT,
        WebhookEventType.SYSTEM_MAINTENANCE,
    ],
    EventDomain.AUTH: [
        WebhookEventType.AUTH_USER_REGISTERED,
        WebhookEventType.AUTH_USER_LOGGED_IN,
        WebhookEventType.AUTH_API_KEY_CREATED,
        WebhookEventType.AUTH_API_KEY_REVOKED,
    ],
    EventDomain.TENANT: [
        WebhookEventType.TENANT_CREATED,
        WebhookEventType.TENANT_UPDATED,
        WebhookEventType.TENANT_SUSPENDED,
        WebhookEventType.TENANT_ACTIVATED,
    ],
}


def get_events_by_domains(domains: Set[EventDomain]) -> List[WebhookEventType]:
    """
    Get all event types for the given domains.
    
    Args:
        domains: Set of EventDomain to filter by
        
    Returns:
        List of WebhookEventType from the requested domains
    """
    events = []
    for domain in domains:
        events.extend(EVENTS_BY_DOMAIN.get(domain, []))
    return events


def is_valid_event_type(event_type: str) -> bool:
    """
    Check if a string is a valid WebhookEventType.
    
    Args:
        event_type: String to check
        
    Returns:
        True if event_type is valid, False otherwise
    """
    try:
        WebhookEventType(event_type)
        return True
    except ValueError:
        return False 