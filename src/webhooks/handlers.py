import logging
import json
import time
from uuid import UUID
from typing import Dict, Any, Optional
import httpx # For making async HTTP requests

from src.schemas.webhooks import WebhookPayload
from src.webhooks.security import generate_signature, SIGNATURE_HEADER, TIMESTAMP_HEADER
from src.webhooks.retry_logic import calculate_retry_delay
# from src.services import webhook_service # For logging delivery attempts
# from celery_app import app as celery_app # If using Celery for background tasks

logger = logging.getLogger(__name__)

# --- Mock Dependencies ---
class MockWebhookService:
    async def log_delivery_attempt(self, *args, **kwargs):
        logger.debug(f"[MOCK] Logging delivery attempt: {kwargs}")
        # In real app, create/update WebhookDeliveryLog entry
        pass
webhook_service = MockWebhookService()

# Mock Celery task decorator
def celery_task(**opts):
    def decorator(func):
        async def wrapper(*args, **kwargs):
            logger.info(f"[MOCK CELERY TASK] Running {func.__name__} with args: {args}, kwargs: {kwargs}")
            # Simulate running the task logic directly
            return await func(*args, **kwargs)
        
        # Simulate adding apply_async for scheduling retries
        async def apply_async(args=(), kwargs={}, countdown=None):
             logger.info(f"[MOCK CELERY TASK] Scheduling {func.__name__} with args: {args}, kwargs: {kwargs}, countdown: {countdown}")
             # In a real app, this adds to Celery queue. Here we could potentially schedule a asyncio task if needed for testing.
             pass
        wrapper.apply_async = apply_async
        return wrapper
    return decorator
# --- End Mock Dependencies ---

# Configuration (could come from settings)
HTTP_TIMEOUT_SECONDS = 10 # Timeout for webhook HTTP requests

# This function would typically be a background task (e.g., Celery)
@celery_task(bind=True, max_retries=None) # Use None for manual retry logic
async def deliver_webhook(self, subscription: Dict[str, Any], payload: Dict[str, Any], attempt: int = 1):
    """
    Task to deliver a single webhook payload to a subscriber endpoint.
    Handles signing, making the request, recording the result, and scheduling retries.

    Args:
        subscription: Dictionary containing subscription details (id, url, secret, tenant_id).
        payload: The WebhookPayload as a dictionary.
        attempt: The current delivery attempt number (1-based).
    """
    # Reconstruct payload model if needed, or assume it's passed correctly serialized
    try:
        webhook_payload = WebhookPayload(**payload)
    except Exception as e:
        logger.error(f"Invalid payload structure received by delivery task: {e}. Payload: {payload}", exc_info=True)
        # Log permanent failure - cannot process this payload
        await webhook_service.log_delivery_attempt(
            tenant_id=subscription.get('tenant_id'), # Ensure tenant_id is in subscription dict
            subscription_id=subscription['id'], 
            event_id=payload.get('event_id'), # Get event_id from dict
            event_type=payload.get('event_type'),
            delivery_attempt=attempt,
            status="failed",
            error_message=f"Invalid payload structure: {e}",
            completed_at=datetime.now(timezone.utc) # Use timezone aware datetime
        )
        return # Stop processing

    subscription_id = subscription['id']
    target_url = subscription['url']
    secret = subscription['secret']
    tenant_id = webhook_payload.tenant_id
    event_id = webhook_payload.event_id
    event_type = webhook_payload.event_type

    logger.info(f"Attempt {attempt}: Delivering webhook for Event ID {event_id} ({event_type}) to Subscription {subscription_id} ({target_url})")

    status_code: Optional[int] = None
    response_body: Optional[str] = None
    error_message: Optional[str] = None
    delivery_status: str = "pending" # Internal status for logging

    try:
        # 1. Prepare payload and signature
        payload_json_bytes = webhook_payload.model_dump_json().encode('utf-8')
        timestamp = str(int(time.time()))
        signature = generate_signature(secret, timestamp, payload_json_bytes)
        
        headers = {
            "Content-Type": "application/json",
            SIGNATURE_HEADER: signature,
            TIMESTAMP_HEADER: timestamp,
            # Add other headers like User-Agent if desired
            "User-Agent": "MyWebApp-WebhookDispatcher/1.0"
        }

        # 2. Make the HTTP POST request
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            response = await client.post(target_url, content=payload_json_bytes, headers=headers)
            status_code = response.status_code
            # Read limited amount of response body for logging, avoid loading huge responses
            response_body = await response.aread(1024) # Read up to 1KB
            response_body = response_body.decode('utf-8', errors='replace')

            # 3. Determine success/failure based on status code
            if 200 <= status_code < 300:
                delivery_status = "delivered"
                logger.info(f"Webhook Event ID {event_id} successfully delivered to {target_url} (Status: {status_code})")
            else:
                delivery_status = "retrying" # Assume retryable unless max attempts reached
                error_message = f"Received non-2xx status code: {status_code}"
                logger.warning(f"Webhook Event ID {event_id} delivery failed to {target_url} (Status: {status_code}). Response sample: {response_body[:200]}")

    except httpx.TimeoutException as e:
        delivery_status = "retrying"
        error_message = f"Request timed out after {HTTP_TIMEOUT_SECONDS} seconds."
        logger.warning(f"Webhook Event ID {event_id} delivery timed out for {target_url}: {e}")
    except httpx.RequestError as e:
        delivery_status = "retrying"
        error_message = f"HTTP request error: {e}"
        logger.warning(f"Webhook Event ID {event_id} delivery request error for {target_url}: {e}")
    except Exception as e:
        delivery_status = "retrying" # Or potentially failed if it's clearly non-retryable
        error_message = f"Unexpected error during delivery: {e}"
        logger.exception(f"Unexpected error delivering webhook Event ID {event_id} to {target_url}")

    # 4. Log the delivery attempt
    completed_at = datetime.now(timezone.utc) if delivery_status == "delivered" else None
    # Use a separate try/except for logging to ensure it happens even if delivery fails
    try:
        await webhook_service.log_delivery_attempt(
            tenant_id=tenant_id,
            subscription_id=subscription_id,
            event_id=event_id,
            event_type=event_type,
            delivery_attempt=attempt,
            status=delivery_status, # Store internal status before retry check
            status_code=status_code,
            response_body=response_body,
            error_message=error_message,
            scheduled_at=datetime.fromtimestamp(int(timestamp), timezone.utc), # Log the signature timestamp as scheduled
            completed_at=completed_at # Only set if delivered now
        )
    except Exception as log_e:
        logger.exception(f"Failed to log webhook delivery attempt for Event ID {event_id}, Subscription {subscription_id}: {log_e}")

    # 5. Schedule retry if needed
    if delivery_status == "retrying":
        retry_delay = calculate_retry_delay(attempt)
        if retry_delay is not None:
            logger.info(f"Scheduling retry attempt {attempt + 1} for Event ID {event_id}, Subscription {subscription_id} in {retry_delay:.2f}s")
            # Use Celery's retry mechanism or schedule a new task with delay
            # Pass original subscription and payload, increment attempt number
            try:
                # Example using Celery's apply_async for delayed retry
                deliver_webhook.apply_async(
                    args=(subscription, payload),
                    kwargs={"attempt": attempt + 1},
                    countdown=retry_delay
                )
            except Exception as schedule_e:
                 logger.exception(f"Failed to schedule webhook retry for Event ID {event_id}, Subscription {subscription_id}: {schedule_e}")
                 # Log failure if scheduling fails? Difficult state.
                 await webhook_service.log_delivery_attempt(
                     tenant_id=tenant_id, subscription_id=subscription_id, event_id=event_id, 
                     event_type=event_type, delivery_attempt=attempt, status="failed", 
                     error_message=f"Retry scheduling failed: {schedule_e}", completed_at=datetime.now(timezone.utc)
                 )
        else:
            # Max retries reached
            logger.error(f"Webhook Event ID {event_id}, Subscription {subscription_id} reached max retries ({attempt}). Marking as failed.")
            await webhook_service.log_delivery_attempt(
                tenant_id=tenant_id, subscription_id=subscription_id, event_id=event_id,
                event_type=event_type, delivery_attempt=attempt, status="failed",
                status_code=status_code, response_body=response_body, error_message=error_message,
                completed_at=datetime.now(timezone.utc)
            )

# Need datetime and timezone for logging
from datetime import datetime, timezone 