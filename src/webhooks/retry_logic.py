import logging
import time
import math
from typing import Optional

logger = logging.getLogger(__name__)

# Configuration for retry strategy (could come from settings)
MAX_RETRIES = 5
INITIAL_BACKOFF_SECONDS = 1 # 1 second
MAX_BACKOFF_SECONDS = 60 * 5 # 5 minutes
BACKOFF_FACTOR = 2
JITTER_FACTOR = 0.1 # Add up to 10% jitter to avoid thundering herd

def calculate_retry_delay(attempt: int) -> Optional[float]:
    """
    Calculates the delay in seconds for the next retry attempt using exponential backoff with jitter.

    Args:
        attempt: The current attempt number (1-based). Failed attempt that needs rescheduling.

    Returns:
        Delay in seconds for the *next* attempt, or None if max retries exceeded.
    """
    next_attempt = attempt + 1
    if next_attempt > MAX_RETRIES:
        logger.warning(f"Max retries ({MAX_RETRIES}) exceeded for attempt {attempt}. No further retry scheduled.")
        return None

    # Calculate base backoff
    backoff = INITIAL_BACKOFF_SECONDS * (BACKOFF_FACTOR ** (attempt - 1))
    
    # Cap the backoff
    backoff = min(backoff, MAX_BACKOFF_SECONDS)
    
    # Add jitter: +/- jitter_factor * backoff
    jitter = backoff * JITTER_FACTOR * (2 * time.time() % 1 - 1) # Simple pseudo-random jitter between +/- JITTER_FACTOR
    delay = backoff + jitter
    
    # Ensure delay is not negative due to jitter
    delay = max(0, delay)
    
    logger.info(f"Calculated retry delay for attempt {next_attempt}: {delay:.2f} seconds (Base: {backoff:.2f}s)")
    return delay

# Example usage (conceptual):
# if delivery_failed:
#     current_attempt = delivery_log.delivery_attempt
#     retry_delay_seconds = calculate_retry_delay(current_attempt)
#     if retry_delay_seconds is not None:
#         schedule_next_delivery_attempt(delivery_log, delay=retry_delay_seconds)
#         update_delivery_log_status(delivery_log, status="retrying")
#     else:
#         update_delivery_log_status(delivery_log, status="failed") 