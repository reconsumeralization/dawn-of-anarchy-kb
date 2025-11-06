import pytest
import time
import math
from unittest.mock import patch

# Import the function and constants to test
from src.webhooks.retry_logic import (
    calculate_retry_delay,
    MAX_RETRIES,
    INITIAL_BACKOFF_SECONDS,
    MAX_BACKOFF_SECONDS,
    BACKOFF_FACTOR,
    JITTER_FACTOR
)

# --- Test Cases for calculate_retry_delay --- 

@patch('time.time', return_value=1700000000.0) # Mock time for deterministic jitter base
def test_first_retry_delay(mock_time):
    """Test delay calculation for the first failed attempt (attempt=1)."""
    attempt = 1
    expected_base_delay = INITIAL_BACKOFF_SECONDS * (BACKOFF_FACTOR ** (attempt - 1))
    calculated_delay = calculate_retry_delay(attempt)
    
    assert calculated_delay is not None
    # Check if the delay is within the expected range considering jitter
    min_expected = expected_base_delay * (1 - JITTER_FACTOR)
    max_expected = expected_base_delay * (1 + JITTER_FACTOR)
    # Allow for slight floating point inaccuracies
    assert min_expected - 0.01 <= calculated_delay <= max_expected + 0.01
    assert calculated_delay >= 0 # Ensure non-negative

@patch('time.time', return_value=1700000000.5) # Slightly different time for jitter
def test_subsequent_retry_increases_delay(mock_time):
    """Test that delays increase for subsequent attempts (before hitting max)."""
    delay_attempt_1 = calculate_retry_delay(1)
    delay_attempt_2 = calculate_retry_delay(2)
    delay_attempt_3 = calculate_retry_delay(3)

    assert delay_attempt_1 is not None
    assert delay_attempt_2 is not None
    assert delay_attempt_3 is not None
    
    # Delays should generally increase, although jitter might cause minor overlaps
    # Check based on expected base delays
    base_delay_1 = INITIAL_BACKOFF_SECONDS * (BACKOFF_FACTOR ** 0)
    base_delay_2 = INITIAL_BACKOFF_SECONDS * (BACKOFF_FACTOR ** 1)
    base_delay_3 = INITIAL_BACKOFF_SECONDS * (BACKOFF_FACTOR ** 2)

    # Allow jitter range
    assert base_delay_1 * (1 - JITTER_FACTOR) - 0.01 <= delay_attempt_1 <= base_delay_1 * (1 + JITTER_FACTOR) + 0.01
    assert base_delay_2 * (1 - JITTER_FACTOR) - 0.01 <= delay_attempt_2 <= base_delay_2 * (1 + JITTER_FACTOR) + 0.01
    assert base_delay_3 * (1 - JITTER_FACTOR) - 0.01 <= delay_attempt_3 <= base_delay_3 * (1 + JITTER_FACTOR) + 0.01

    # Ensure the core exponential increase holds despite jitter
    assert delay_attempt_2 > delay_attempt_1 * (BACKOFF_FACTOR / 2) # Check it roughly doubled
    assert delay_attempt_3 > delay_attempt_2 * (BACKOFF_FACTOR / 2)


@patch('time.time', return_value=1700000001.0)
def test_max_backoff_cap(mock_time):
    """Test that the delay is capped at MAX_BACKOFF_SECONDS."""
    # Find an attempt number where the base delay would exceed the cap
    # base = initial * factor^(attempt-1)
    # log_factor(base / initial) = attempt - 1
    # attempt > log_factor(MAX_BACKOFF / initial) + 1
    if INITIAL_BACKOFF_SECONDS <= 0 or BACKOFF_FACTOR <= 1:
        pytest.skip("Cannot test max backoff cap with non-positive initial backoff or factor <= 1")
        
    attempt_exceeding_cap = math.ceil(math.log(MAX_BACKOFF_SECONDS / INITIAL_BACKOFF_SECONDS, BACKOFF_FACTOR)) + 1

    if attempt_exceeding_cap >= MAX_RETRIES:
         pytest.skip("Calculated attempt exceeding cap is beyond max retries.")

    calculated_delay = calculate_retry_delay(attempt_exceeding_cap)
    assert calculated_delay is not None

    # Check that the calculated delay does not significantly exceed the cap (allowing for jitter)
    max_expected = MAX_BACKOFF_SECONDS * (1 + JITTER_FACTOR)
    assert calculated_delay <= max_expected + 0.01
    # Also check it's reasonably close to the cap from below
    min_expected = MAX_BACKOFF_SECONDS * (1 - JITTER_FACTOR)
    assert calculated_delay >= min_expected - 0.01


def test_max_retries_exceeded():
    """Test that None is returned when the attempt number reaches MAX_RETRIES."""
    # The function checks for next_attempt > MAX_RETRIES, so test attempt = MAX_RETRIES
    attempt = MAX_RETRIES
    calculated_delay = calculate_retry_delay(attempt)
    assert calculated_delay is None

def test_jitter_variation():
    """Test that jitter introduces variability for the same attempt number."""
    attempt = 2 # Choose an attempt number
    delays = set()

    # Mock time.time() to return different values across calls
    with patch('time.time', side_effect=[1700000000.1, 1700000000.2, 1700000000.3, 1700000000.4, 1700000000.5]):
        for _ in range(5):
            delay = calculate_retry_delay(attempt)
            assert delay is not None
            delays.add(delay)
            
    # Expect multiple different delay values due to jitter
    assert len(delays) > 1, "Jitter did not produce different delay values"

@patch('time.time', return_value=1700000000.99) # Mock time to potentially create negative jitter
def test_delay_non_negative(mock_time):
    """Test that the calculated delay is never negative, even with jitter."""
    # Test across several attempts
    for attempt in range(1, MAX_RETRIES):
        delay = calculate_retry_delay(attempt)
        assert delay is not None
        assert delay >= 0, f"Delay for attempt {attempt} was negative: {delay}" 