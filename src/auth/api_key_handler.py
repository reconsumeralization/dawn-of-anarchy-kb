"""
Handles API Key generation, validation, and lifecycle management.
"""

import logging
import secrets
import hashlib
import hmac
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Set
from uuid import UUID

# --- Dependencies ---
from config.settings import settings
from src.auth.models import APIKeyInDB, APIKeyPrincipal, APIKeyStatus
from src.exceptions.api_exceptions import AuthenticationFailedException, AuthorizationFailedException
from src.lib.audit_logger import audit_log # Placeholder import
from src.lib.localization import _ # Placeholder import
from src.permissions.checker import get_permissions_from_scopes # Placeholder permission resolver

logger = logging.getLogger(__name__)

# --- Database Interaction Placeholders --- 
# In a real app, these would interact with a database access layer (e.g., SQLAlchemy repository)

async def _get_api_key_record_by_prefix(prefix: str) -> Optional[APIKeyInDB]:
    """(Placeholder) Fetches API key details from DB based on the prefix."""
    # Simulate DB lookup - Replace with actual DB query
    # IMPORTANT: Ensure the query efficiently uses an index on `key_prefix`
    logger.debug(f"DB Lookup: Searching for API key with prefix: {prefix}")
    # --- Replace Mock with DB call --- 
    if prefix == "sk_live_valid":
        # Simulate a valid key found
        return APIKeyInDB(
            id=UUID("a1b2c3d4-e5f6-7890-1234-567890abcdef"),
            tenant_id=UUID("t1a1b2c3-e5f6-7890-1234-000000000001"),
            user_id=UUID("u1a1b2c3-e5f6-7890-1234-000000000011"),
            name="Valid Test Key",
            key_prefix="sk_live_valid",
            hashed_key=hashlib.sha256("correct_secret".encode()).hexdigest(), # Hashed secret
            scopes=["product:read:tenant", "order:create:own"],
            expires_at=None,
            last_used_at=None,
            status=APIKeyStatus.ACTIVE,
            created_at=datetime.now(timezone.utc) - timedelta(days=1),
            updated_at=datetime.now(timezone.utc) - timedelta(days=1),
            deleted_at=None
        )
    elif prefix == "sk_test_expired":
         return APIKeyInDB(
            id=UUID("a1b2c3d4-e5f6-7890-1234-567890abcdee"),
            tenant_id=UUID("t1a1b2c3-e5f6-7890-1234-000000000001"),
            user_id=None,
            name="Expired Test Key",
            key_prefix="sk_test_expired",
            hashed_key=hashlib.sha256("expired_secret".encode()).hexdigest(),
            scopes=["product:read:tenant"],
            expires_at=datetime.now(timezone.utc) - timedelta(hours=1), # Expired
            last_used_at=None,
            status=APIKeyStatus.ACTIVE,
            created_at=datetime.now(timezone.utc) - timedelta(days=1),
            updated_at=datetime.now(timezone.utc) - timedelta(days=1),
            deleted_at=None
        )
    elif prefix == "sk_live_revoked":
         return APIKeyInDB(
            id=UUID("a1b2c3d4-e5f6-7890-1234-567890abcdff"),
            tenant_id=UUID("t1a1b2c3-e5f6-7890-1234-000000000002"),
            user_id=None,
            name="Revoked Key",
            key_prefix="sk_live_revoked",
            hashed_key=hashlib.sha256("revoked_secret".encode()).hexdigest(),
            scopes=[],
            expires_at=None,
            last_used_at=None,
            status=APIKeyStatus.REVOKED, # Revoked
            created_at=datetime.now(timezone.utc) - timedelta(days=1),
            updated_at=datetime.now(timezone.utc) - timedelta(days=1),
            deleted_at=datetime.now(timezone.utc) - timedelta(minutes=30) # Soft deleted
        )
    # --- End Replace Mock --- 
    return None

async def _update_api_key_last_used(key_id: UUID) -> None:
    """(Placeholder) Updates the last_used_at timestamp for the key."""
    # Simulate DB update - Replace with actual DB query
    logger.info(f"DB Update: Updating last_used_at for API key {key_id}")
    # --- Replace Mock with DB call --- 
    # In a real async app, ensure the DB call is awaited:
    # await db.execute(update(APIKeyModel).where(APIKeyModel.id == key_id).values(last_used_at=datetime.now(timezone.utc)))
    # await db.commit()
    # Simulate delay:
    # await asyncio.sleep(0.01) 
    # --- End Replace Mock --- 
    pass

# --- Constants --- 

KEY_PREFIX_LENGTH = 12 # e.g., "sk_live_" + 4 random chars
SECRET_LENGTH = 32 # Length of the secure random secret part

# --- Core Validation Logic --- 

def _parse_key(provided_key: str) -> tuple[str, str]:
    """Splits key into prefix and secret, basic format validation."""
    if not provided_key or '_' not in provided_key:
        # Avoid logging the key itself in case of accidental exposure
        logger.warning("Malformed API key format detected (no separator or empty).")
        raise AuthenticationFailedException(_("Malformed API key format."))
        
    # Split only on the first two underscores to handle potential secrets with underscores
    parts = provided_key.split('_', 2) 
    if len(parts) != 3 or not parts[0] or not parts[1] or not parts[2]:
         logger.warning("Malformed API key format detected (incorrect parts).")
         raise AuthenticationFailedException(_("Malformed API key format."))
         
    prefix = f"{parts[0]}_{parts[1]}_" # Reconstruct prefix (e.g., sk_live_)
    secret = parts[2]
    
    # Optional: Add stricter checks on prefix format/length if needed
    # Example: if not re.match(r"^(sk|pk)_(live|test)_$", prefix):
    #              raise AuthenticationFailedException(...) 
    
    return prefix, secret
    

async def validate_api_key(provided_key: str) -> APIKeyPrincipal:
    """
    Validates a provided API key against stored records.

    Steps:
    1. Parse the key into prefix and secret.
    2. Lookup key record by prefix in the database.
    3. Check key status (active, not expired, not deleted).
    4. Hash the provided secret part.
    5. Perform timing-safe comparison with the stored hash.
    6. If valid, update last_used_at timestamp.
    7. Resolve permissions based on key scopes.
    8. Return an APIKeyPrincipal representing the authenticated identity.

    Args:
        provided_key: The full API key string provided by the client.

    Returns:
        APIKeyPrincipal: Object representing the authenticated context.

    Raises:
        AuthenticationFailedException: If the key is invalid, not found, expired, revoked, or malformed.
        AuthorizationFailedException: Potentially if key exists but lacks basic tenant access (though usually handled by not finding key for tenant).
        Exception: For unexpected database or internal errors.
    """
    try:
        prefix, provided_secret = _parse_key(provided_key)
    except AuthenticationFailedException as e:
        # Audit failure for malformed key
        audit_log(
            event_type="AUTH_API_KEY_FAILURE",
            details="API Key validation failed (malformed format)",
            status="FAILURE"
        )
        raise e # Re-raise the specific exception with localized message

    # 1. Lookup key record by prefix
    # Note: Tenant isolation should ideally happen at the DB query level
    # E.g., _get_api_key_record_by_prefix(prefix, tenant_id=current_tenant_context)
    key_record = await _get_api_key_record_by_prefix(prefix)

    if not key_record:
        logger.warning(f"API Key Validation Failed: Prefix not found. Prefix: {prefix}")
        # Audit failure for not found key
        audit_log(
            event_type="AUTH_API_KEY_FAILURE",
            details=f"API Key validation failed (prefix not found: {prefix})",
            status="FAILURE"
        )
        raise AuthenticationFailedException(_("Invalid API key.")) # Generic message

    # Tenant ID is implicitly validated if the DB query includes tenant_id

    # 2. Check status and expiry
    if key_record.status != APIKeyStatus.ACTIVE or key_record.deleted_at is not None:
        logger.warning(f"API Key Validation Failed: Key revoked or deleted. Key ID: {key_record.id}, Status: {key_record.status}")
        audit_log(
            event_type="AUTH_API_KEY_FAILURE",
            tenant_id=key_record.tenant_id,
            user_id=key_record.user_id,
            details=f"API Key validation failed (revoked/deleted) for key ID {key_record.id}",
            status="FAILURE",
            target_resource_id=str(key_record.id),
            target_resource_type="APIKey"
        )
        raise AuthenticationFailedException(_("API key has been revoked."))

    if key_record.expires_at and key_record.expires_at < datetime.now(timezone.utc):
        logger.warning(f"API Key Validation Failed: Key expired. Key ID: {key_record.id}, Expires: {key_record.expires_at}")
        audit_log(
            event_type="AUTH_API_KEY_FAILURE",
            tenant_id=key_record.tenant_id,
            user_id=key_record.user_id,
            details=f"API Key validation failed (expired) for key ID {key_record.id}",
            status="FAILURE",
            target_resource_id=str(key_record.id),
            target_resource_type="APIKey"
        )
        raise AuthenticationFailedException(_("API key has expired."))

    # 3. Hash provided secret and compare securely
    try:
        # Using SHA256 for the hash as per the example generation logic.
        # If using Argon2/Bcrypt (like passwords), use the password_hasher.verify_password method.
        provided_hash = hashlib.sha256(provided_secret.encode()).hexdigest()
        # Use hmac.compare_digest for timing-attack resistance
        is_match = hmac.compare_digest(key_record.hashed_key, provided_hash)
    except Exception as e:
        # Log error during hashing/comparison but treat as mismatch
        logger.error(f"Error during API key hash comparison for Key ID {key_record.id}: {e}", exc_info=True)
        is_match = False
        
    if not is_match:
        logger.warning(f"API Key Validation Failed: Hash mismatch. Key ID: {key_record.id}")
        audit_log(
            event_type="AUTH_API_KEY_FAILURE",
            tenant_id=key_record.tenant_id,
            user_id=key_record.user_id,
            details=f"API Key validation failed (hash mismatch) for key ID {key_record.id}",
            status="FAILURE",
            target_resource_id=str(key_record.id),
            target_resource_type="APIKey"
        )
        raise AuthenticationFailedException(_("Invalid API key.")) # Generic message

    # 4. Key is valid - Update last used time (best effort)
    try:
        await _update_api_key_last_used(key_record.id)
    except Exception as e:
        logger.error(f"Failed to update last_used_at for API key {key_record.id}: {e}", exc_info=True)
        # Do not fail the authentication if this update fails

    # 5. Resolve permissions based on scopes
    # This might involve looking up roles/permissions if scopes contain role names
    try:
        resolved_permissions: Set[str] = await get_permissions_from_scopes(key_record.tenant_id, key_record.scopes or [])
    except Exception as e:
         logger.error(f"Failed to resolve permissions for API key {key_record.id}: {e}", exc_info=True)
         # Decide on behaviour: fail auth or allow auth with empty permissions?
         # Failing auth is safer if permissions are critical.
         audit_log(
            event_type="AUTH_API_KEY_FAILURE",
            tenant_id=key_record.tenant_id,
            user_id=key_record.user_id,
            details=f"Failed to resolve permissions for key ID {key_record.id}: {e}",
            status="FAILURE",
            target_resource_id=str(key_record.id),
            target_resource_type="APIKey"
         )
         raise AuthenticationFailedException(_("Could not resolve permissions for API key.")) from e
         
    # 6. Audit successful validation
    audit_log(
        event_type="AUTH_API_KEY_SUCCESS",
        tenant_id=key_record.tenant_id,
        user_id=key_record.user_id,
        details=f"API Key validated successfully: {key_record.id} (Name: {key_record.name})",
        status="SUCCESS",
        target_resource_id=str(key_record.id),
        target_resource_type="APIKey"
    )

    # 7. Create and return principal
    principal = APIKeyPrincipal(
        key_id=key_record.id,
        tenant_id=key_record.tenant_id,
        user_id=key_record.user_id,
        scopes=key_record.scopes or [],
        permissions=list(resolved_permissions), # Convert set to list for model
        is_authenticated=True
    )

    logger.info(f"API Key authentication successful for Key ID: {principal.key_id}, Tenant ID: {principal.tenant_id}")
    return principal


# --- Key Generation Logic (Example - Typically part of CRUD API) --- 

def generate_api_key(prefix: str = "sk_live_") -> tuple[str, str]:
    """
    Generates a new API key (prefix + secret) and its SHA256 hash.
    Note: This is for demonstration; actual storage happens elsewhere.

    Args:
        prefix: The prefix for the key (e.g., "sk_live_", "pk_test_").

    Returns:
        A tuple containing: (full_api_key, hashed_secret)
    """
    # Generate a secure random secret
    secret = secrets.token_urlsafe(SECRET_LENGTH) 
    full_key = f"{prefix}{secret}"
    
    # Hash only the secret part for storage
    # Consider using a stronger hash like Argon2/Bcrypt if performance allows,
    # treating the secret like a password, or HMAC with a server secret.
    # SHA256 is common but less resistant to offline attacks if the hash leaks.
    hashed_secret = hashlib.sha256(secret.encode()).hexdigest()
    
    return full_key, hashed_secret

# Note: Need to add unit tests for `validate_api_key` covering all failure modes
# (not found, revoked, expired, bad format, hash mismatch) and success cases.
# Requires mocking _get_api_key_record_by_prefix, _update_api_key_last_used,
# get_permissions_from_scopes, and audit_log. 