"""
Password Hashing Utilities using Passlib.

Provides functions to securely hash and verify passwords using Argon2id,
incorporating a system-wide pepper.
"""

import logging
from passlib.context import CryptContext
from passlib.exc import UnknownHashError, MalformedHashError

# Import settings to get the pepper
# In a real application, dependency injection might be preferred
from config.settings import settings

logger = logging.getLogger(__name__)

# --- Configuration --- 

# Recommended Argon2id parameters (adjust cost factors based on security needs vs. performance)
# time_cost=3, memory_cost=65536 (64 MiB), parallelism=4
# These defaults are generally strong.
_crypt_context = CryptContext(
    schemes=["argon2", "bcrypt"],  # Default is argon2, bcrypt is for legacy support/upgrades
    deprecated="auto",          # Automatically mark older hashes (like bcrypt) as deprecated
    # Argon2 specific options:
    argon2__memory_cost=settings.auth.argon2_memory_cost, # Example: 65536 (64 MiB)
    argon2__time_cost=settings.auth.argon2_time_cost,       # Example: 3
    argon2__parallelism=settings.auth.argon2_parallelism, # Example: 4
)

_PASSWORD_PEPPER = settings.auth.password_pepper # Fetch pepper from settings

if not _PASSWORD_PEPPER or len(_PASSWORD_PEPPER) < 16:
    logger.critical("AUTH_PASSWORD_PEPPER setting is missing or too short! This is insecure.")
    # In a real app, you might raise an ImproperlyConfigured error here to halt startup.
    # raise ImproperlyConfigured("AUTH_PASSWORD_PEPPER must be set to a strong, unique secret.")
    _PASSWORD_PEPPER = "default_insecure_pepper_change_me" # Fallback ONLY for demonstration


# --- Hashing Functions ---

def _add_pepper(password: str, pepper: str) -> str:
    """Combines password and pepper before hashing."""
    # Simple concatenation is generally fine if pepper is strong and secret
    return password + pepper

def hash_password(plain_password: str) -> str:
    """
    Hashes a plain text password using the configured context (Argon2id with pepper).

    Args:
        plain_password: The password to hash.

    Returns:
        The resulting password hash string.
        
    Raises:
        ValueError: If the password is empty or hashing fails unexpectedly.
    """
    if not plain_password:
        raise ValueError("Password cannot be empty.")
        
    password_with_pepper = _add_pepper(plain_password, _PASSWORD_PEPPER)
    
    try:
        hashed = _crypt_context.hash(password_with_pepper)
        if not hashed:
             # This should ideally not happen with passlib if context is valid
             raise ValueError("Password hashing returned an empty result.")
        return hashed
    except Exception as e:
        logger.exception("Password hashing failed unexpectedly.")
        raise ValueError(f"Password hashing failed: {e}") from e

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plain text password against a stored hash, considering the pepper.
    Uses timing-attack resistant comparison.

    Args:
        plain_password: The plain text password attempt.
        hashed_password: The stored password hash.

    Returns:
        True if the password matches the hash, False otherwise.
    """
    if not plain_password or not hashed_password:
        return False # Cannot verify empty inputs
        
    password_with_pepper = _add_pepper(plain_password, _PASSWORD_PEPPER)
    
    try:
        # Passlib's verify handles timing attacks inherently
        is_valid = _crypt_context.verify(password_with_pepper, hashed_password)
        return is_valid
    except (UnknownHashError, MalformedHashError) as e:
        # Hash is not recognized by the context or is corrupted
        logger.warning(f"Password verification failed due to unrecognized/malformed hash: {e}")
        return False
    except Exception as e:
        # Log unexpected errors during verification but still return False
        logger.exception(f"Password verification failed unexpectedly for hash: {hashed_password[:10]}...")
        return False

def needs_rehash(hashed_password: str) -> bool:
    """
    Checks if the provided hash uses outdated algorithms or parameters
    according to the current CryptContext configuration.

    Args:
        hashed_password: The stored password hash to check.

    Returns:
        True if the hash should be updated (e.g., after successful verification),
        False otherwise.
    """
    if not hashed_password:
        return False
        
    try:
        # Checks if the hash uses a deprecated scheme or outdated rounds/parameters
        return _crypt_context.needs_update(hashed_password)
    except (UnknownHashError, MalformedHashError):
        # If the hash is bad, it technically doesn't need an update, but indicates a problem
        logger.warning(f"needs_rehash called on unrecognized/malformed hash: {hashed_password[:10]}...")
        return False
    except Exception:
        logger.exception(f"needs_rehash failed unexpectedly for hash: {hashed_password[:10]}...")
        return False # Fail safe

# Note: Unit tests should be added for this module to cover hashing, verification,
# edge cases (empty inputs), pepper handling, and rehash logic. 