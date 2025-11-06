import hashlib
import hmac
import logging
import time
from typing import Optional

logger = logging.getLogger(__name__)

SIGNATURE_HEADER = "X-App-Signature-256" # Example header name
TIMESTAMP_HEADER = "X-App-Timestamp" # Example header name
SIGNATURE_VERSION = "v1" # Version prefix for the signature string

# Define acceptable time drift for timestamp validation (e.g., 5 minutes)
MAX_TIMESTAMP_DRIFT_SECONDS = 300

def generate_signature(secret: str, timestamp: str, payload: bytes) -> str:
    """
    Generates an HMAC-SHA256 signature for the webhook payload.

    Args:
        secret: The webhook subscription's unique signing secret.
        timestamp: The UNIX timestamp string of when the request is sent.
        payload: The raw request body bytes.

    Returns:
        A string containing the version and the hex digest of the HMAC signature.
        Example: "v1=a9ff..."
    """
    if not isinstance(payload, bytes):
        raise TypeError("Payload must be bytes for signature generation.")

    # Construct the message to sign: timestamp + '.' + payload
    message = f"{timestamp}.".encode('utf-8') + payload
    
    # Calculate HMAC-SHA256
    signature_hash = hmac.new(secret.encode('utf-8'), message, hashlib.sha256).hexdigest()
    
    # Prepend version
    signed_signature = f"{SIGNATURE_VERSION}={signature_hash}"
    logger.debug(f"Generated signature: {signed_signature[:15]}... for timestamp {timestamp}")
    return signed_signature

def verify_signature(secret: str, received_signature: Optional[str], timestamp_str: Optional[str], payload: bytes) -> bool:
    """
    Verifies the received HMAC-SHA256 signature against a calculated signature.
    Also checks the timestamp for validity to prevent replay attacks.

    Args:
        secret: The expected webhook subscription's signing secret.
        received_signature: The signature string received from the header (e.g., "v1=abc...").
        timestamp_str: The timestamp string received from the header.
        payload: The raw request body bytes.

    Returns:
        True if the signature is valid and the timestamp is within acceptable drift, False otherwise.
    """
    if not received_signature or not timestamp_str:
        logger.warning("Missing signature or timestamp header for webhook verification.")
        return False

    if not isinstance(payload, bytes):
        logger.error("Payload must be bytes for signature verification.")
        return False # Or raise TypeError

    # 1. Validate Timestamp
    try:
        timestamp = int(timestamp_str)
        current_time = int(time.time())
        time_drift = abs(current_time - timestamp)
        
        if time_drift > MAX_TIMESTAMP_DRIFT_SECONDS:
            logger.warning(f"Webhook timestamp ({timestamp}) differs from server time ({current_time}) by {time_drift}s, exceeding max drift ({MAX_TIMESTAMP_DRIFT_SECONDS}s). Potential replay attack.")
            return False
    except ValueError:
        logger.warning(f"Invalid timestamp format received: {timestamp_str}")
        return False

    # 2. Extract version and signature hash
    try:
        version, signature_hash = received_signature.split('=', 1)
    except ValueError:
        logger.warning(f"Invalid signature format received: {received_signature}")
        return False

    if version != SIGNATURE_VERSION:
        logger.warning(f"Unsupported signature version received: {version}")
        return False

    # 3. Calculate expected signature
    try:
        expected_signature = generate_signature(secret, timestamp_str, payload)
        expected_hash = expected_signature.split('=', 1)[1]
    except Exception as e:
        logger.error(f"Error calculating expected signature during verification: {e}", exc_info=True)
        return False # Fail verification if calculation fails

    # 4. Compare signatures securely
    # Use hmac.compare_digest for timing attack resistance
    is_valid = hmac.compare_digest(signature_hash, expected_hash)
    
    if not is_valid:
        logger.warning(f"Webhook signature mismatch. Received: {signature_hash[:10]}..., Expected: {expected_hash[:10]}... for timestamp {timestamp_str}")
        
    return is_valid

# Example Usage (Conceptual in webhook handler):
#
# async def handle_incoming_webhook(request: Request):
#     payload = await request.body()
#     signature = request.headers.get(SIGNATURE_HEADER)
#     timestamp = request.headers.get(TIMESTAMP_HEADER)
#     
#     # Assume subscription and secret are retrieved based on request path/headers
#     subscription_secret = get_secret_for_subscription(...)
#     
#     if verify_signature(subscription_secret, signature, timestamp, payload):
#         # Signature is valid, process the payload
#         process_webhook(json.loads(payload))
#         return Response(status_code=200)
#     else:
#         # Signature is invalid
#         return Response(status_code=400, content="Invalid signature") 