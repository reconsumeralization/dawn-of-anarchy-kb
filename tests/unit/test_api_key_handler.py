import pytest
from unittest.mock import patch, MagicMock
from uuid import uuid4, UUID
from datetime import datetime, timedelta, timezone

# Assume the handler, exceptions, and data structures are in this module
from src.auth.api_key_handler import (
    validate_api_key,
    ValidatedAPIKey,
    APIKeyHandlingError,
    InvalidAPIKeyFormatError,
    APIKeyNotFoundError,
    InvalidAPIKeyCredentialsError,
    APIKeyInactiveError,
    APIKeyExpiredError,
    InsufficientScopeError,
    MockAPIKeyRecordFromDB, # Import the mock DB record for testing
    API_KEY_SEPARATOR
)

# --- Test Data ---

VALID_PREFIX = "sk_live"
VALID_SECRET = "aVerySecretKeyPartThatIsLongEnough"
VALID_KEY_STRING = f"{VALID_PREFIX}{API_KEY_SEPARATOR}{VALID_SECRET}"
VALID_TENANT_ID = uuid4()
VALID_USER_ID = uuid4()
VALID_KEY_ID = uuid4()
VALID_SCOPES = ["product:read", "order:read", "webhook:read"]
VALID_HASHED_KEY = "$argon2id$v=19$m=102400,t=2,p=8$SALTsaltSALTsalt$HASHhashHASHhashHASH" # Example hash

FUTURE_EXPIRY = datetime.now(timezone.utc) + timedelta(days=30)
PAST_EXPIRY = datetime.now(timezone.utc) - timedelta(days=1)

# --- Fixtures ---

@pytest.fixture
def mock_db_lookup():
    """Mocks the get_api_key_by_prefix function."""
    with patch("src.auth.api_key_handler.get_api_key_by_prefix") as mock_func:
        yield mock_func

@pytest.fixture
def mock_db_update():
    """Mocks the update_api_key_last_used function."""
    with patch("src.auth.api_key_handler.update_api_key_last_used") as mock_func:
        yield mock_func

@pytest.fixture
def mock_hasher():
    """Mocks the verify_password function from password_hasher."""
    with patch("src.auth.api_key_handler.verify_password") as mock_func:
        yield mock_func

@pytest.fixture
def mock_audit():
    """Mocks the audit_log function."""
    with patch("src.auth.api_key_handler.audit_log") as mock_func:
        yield mock_func

@pytest.fixture
def mock_datetime():
    """Mocks datetime.now for predictable time checks."""
    # Important: Use wraps=datetime if you want other datetime methods to work
    with patch("src.auth.api_key_handler.datetime", wraps=datetime) as mock_dt:
        mock_dt.now.return_value = datetime(2023, 10, 27, 12, 0, 0, tzinfo=timezone.utc)
        yield mock_dt

# --- Test Cases ---

# == Validation Success ==

def test_validate_api_key_success(mock_db_lookup, mock_db_update, mock_hasher, mock_audit, mock_datetime):
    """Test successful validation of a valid, active, non-expired key."""
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=VALID_SCOPES, expires_at=FUTURE_EXPIRY, is_active=True,
        deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record
    mock_hasher.return_value = True # Simulate correct secret verification

    validated_key = validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID)

    assert isinstance(validated_key, ValidatedAPIKey)
    assert validated_key.key_id == VALID_KEY_ID
    assert validated_key.tenant_id == VALID_TENANT_ID
    assert validated_key.user_id == VALID_USER_ID
    assert validated_key.scopes == set(VALID_SCOPES)

    mock_db_lookup.assert_called_once_with(prefix=VALID_PREFIX, tenant_id=VALID_TENANT_ID)
    mock_hasher.assert_called_once_with(VALID_SECRET, VALID_HASHED_KEY, pepper=None)
    mock_db_update.assert_called_once_with(VALID_KEY_ID, mock_datetime.now(timezone.utc))
    mock_audit.assert_called_with(
        event_type='API_KEY_VALIDATION_SUCCESS', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        details=f"API key validated successfully: {VALID_KEY_ID}", status='SUCCESS',
        target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey'
    )

def test_validate_api_key_success_with_pepper(mock_db_lookup, mock_db_update, mock_hasher, mock_audit, mock_datetime):
    """Test successful validation with pepper."""
    test_pepper = "pepper123"
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=VALID_SCOPES, expires_at=None, is_active=True, # No expiry
        deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record
    mock_hasher.return_value = True

    validated_key = validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID, api_key_pepper=test_pepper)

    assert isinstance(validated_key, ValidatedAPIKey)
    mock_hasher.assert_called_once_with(VALID_SECRET, VALID_HASHED_KEY, pepper=test_pepper)
    mock_audit.assert_called_with(event_type='API_KEY_VALIDATION_SUCCESS', status='SUCCESS', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID, target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey', details=f"API key validated successfully: {VALID_KEY_ID}")

# == Format Errors ==

@pytest.mark.parametrize(
    "key_input",
    [
        None,
        "",
        "short",
        "no_separator",
        "_startswithsep",
        f"endswithsep{API_KEY_SEPARATOR}"
    ]
)
def test_validate_api_key_invalid_format(key_input, mock_db_lookup, mock_audit):
    """Test various invalid key formats."""
    with pytest.raises(InvalidAPIKeyFormatError):
        validate_api_key(key_input, VALID_TENANT_ID)
    mock_db_lookup.assert_not_called()
    mock_audit.assert_called_with(
        event_type='API_KEY_VALIDATION_FAILED', tenant_id=VALID_TENANT_ID,
        details=pytest.approx("Invalid API key format"), status='FAILURE' # Match based on detail content
    )

# == Lookup / Credential Errors ==

def test_validate_api_key_not_found(mock_db_lookup, mock_hasher, mock_audit):
    """Test key prefix not found in DB."""
    mock_db_lookup.return_value = None # Simulate DB miss

    with pytest.raises(APIKeyNotFoundError):
        validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID)

    mock_db_lookup.assert_called_once_with(prefix=VALID_PREFIX, tenant_id=VALID_TENANT_ID)
    mock_hasher.assert_not_called()
    mock_audit.assert_called_with(
        event_type='API_KEY_VALIDATION_FAILED', tenant_id=VALID_TENANT_ID,
        details=f"API key prefix not found: {VALID_PREFIX}", status='FAILURE'
    )

def test_validate_api_key_wrong_secret(mock_db_lookup, mock_hasher, mock_audit):
    """Test key found, but secret verification fails."""
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=VALID_SCOPES, expires_at=None, is_active=True,
        deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record
    mock_hasher.return_value = False # Simulate WRONG secret

    with pytest.raises(InvalidAPIKeyCredentialsError):
        validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID)

    mock_db_lookup.assert_called_once_with(prefix=VALID_PREFIX, tenant_id=VALID_TENANT_ID)
    mock_hasher.assert_called_once_with(VALID_SECRET, VALID_HASHED_KEY, pepper=None)
    mock_audit.assert_called_with(
        event_type='API_KEY_VALIDATION_FAILED', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        details=f"Invalid secret part provided for key: {VALID_KEY_ID}", status='FAILURE',
        target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey'
    )

def test_validate_api_key_wrong_pepper_on_verify(mock_db_lookup, mock_hasher, mock_audit):
    """Test key found, correct secret, but wrong pepper provided during verify."""
    test_pepper_used = "pepper123"
    test_pepper_wrong = "wrong456"
    # Assume hash was created WITH test_pepper_used
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key="hash_created_with_pepper123",
        scopes=VALID_SCOPES, expires_at=None, is_active=True,
        deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record
    # Mock hasher: return True only if the correct pepper is passed
    mock_hasher.side_effect = lambda p, h, pepper: (p == VALID_SECRET and h == mock_record.hashed_key and pepper == test_pepper_used)

    # Verification should FAIL if wrong pepper is provided to validate_api_key
    with pytest.raises(InvalidAPIKeyCredentialsError):
        validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID, api_key_pepper=test_pepper_wrong)

    mock_hasher.assert_called_with(VALID_SECRET, mock_record.hashed_key, pepper=test_pepper_wrong)
    mock_audit.assert_called_with(event_type='API_KEY_VALIDATION_FAILED', status='FAILURE', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID, target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey', details=f"Invalid secret part provided for key: {VALID_KEY_ID}")

# == Status & Expiry Checks ==

def test_validate_api_key_inactive(mock_db_lookup, mock_hasher, mock_audit):
    """Test validation fails if key is inactive."""
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=VALID_SCOPES, expires_at=None, is_active=False, # INACTIVE
        deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record

    with pytest.raises(APIKeyInactiveError):
        validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID)

    mock_db_lookup.assert_called_once_with(prefix=VALID_PREFIX, tenant_id=VALID_TENANT_ID)
    mock_hasher.assert_not_called() # Should fail before hash verification
    mock_audit.assert_called_with(
        event_type='API_KEY_VALIDATION_FAILED', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        details=f"Attempt to use inactive/deleted key: {VALID_KEY_ID}", status='FAILURE',
        target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey'
    )

def test_validate_api_key_deleted(mock_db_lookup, mock_hasher, mock_audit):
    """Test validation fails if key is soft-deleted."""
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=VALID_SCOPES, expires_at=None, is_active=True,
        deleted_at=datetime.now(timezone.utc), # DELETED
        last_used_at=None
    )
    mock_db_lookup.return_value = mock_record

    with pytest.raises(APIKeyInactiveError): # Same error as inactive
        validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID)

    mock_db_lookup.assert_called_once_with(prefix=VALID_PREFIX, tenant_id=VALID_TENANT_ID)
    mock_hasher.assert_not_called()
    mock_audit.assert_called_with(
        event_type='API_KEY_VALIDATION_FAILED', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        details=f"Attempt to use inactive/deleted key: {VALID_KEY_ID}", status='FAILURE',
        target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey'
    )

def test_validate_api_key_expired(mock_db_lookup, mock_hasher, mock_audit, mock_datetime):
    """Test validation fails if key expiry is in the past."""
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=VALID_SCOPES, expires_at=PAST_EXPIRY, # EXPIRED
        is_active=True, deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record

    with pytest.raises(APIKeyExpiredError):
        validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID)

    mock_db_lookup.assert_called_once_with(prefix=VALID_PREFIX, tenant_id=VALID_TENANT_ID)
    mock_hasher.assert_not_called()
    mock_audit.assert_called_with(
        event_type='API_KEY_VALIDATION_FAILED', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        details=f"Attempt to use expired key: {VALID_KEY_ID}", status='FAILURE',
        target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey'
    )

# == Scope Checks ==

def test_validate_api_key_success_no_scopes_required(mock_db_lookup, mock_hasher, mock_audit):
    """Test success when key is valid and no specific scopes are required."""
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=VALID_SCOPES, expires_at=None, is_active=True,
        deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record
    mock_hasher.return_value = True

    # Pass required_scopes=None
    validated_key = validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID, required_scopes=None)

    assert isinstance(validated_key, ValidatedAPIKey)
    mock_audit.assert_called_with(event_type='API_KEY_VALIDATION_SUCCESS', status='SUCCESS', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID, target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey', details=f"API key validated successfully: {VALID_KEY_ID}")

def test_validate_api_key_success_scopes_match(mock_db_lookup, mock_hasher, mock_audit):
    """Test success when key has the required scopes."""
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=["product:read", "order:read", "webhook:manage"], # Has these scopes
        expires_at=None, is_active=True, deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record
    mock_hasher.return_value = True

    required = {"product:read", "order:read"}
    validated_key = validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID, required_scopes=required)

    assert isinstance(validated_key, ValidatedAPIKey)
    assert validated_key.scopes == {"product:read", "order:read", "webhook:manage"}
    mock_audit.assert_called_with(event_type='API_KEY_VALIDATION_SUCCESS', status='SUCCESS', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID, target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey', details=f"API key validated successfully: {VALID_KEY_ID}")

def test_validate_api_key_insufficient_scopes(mock_db_lookup, mock_hasher, mock_audit):
    """Test failure when key lacks one or more required scopes."""
    granted_scopes = ["product:read", "order:read"]
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=granted_scopes,
        expires_at=None, is_active=True, deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record
    mock_hasher.return_value = True # Hash verification succeeds

    required = {"product:read", "order:write"} # Requires write scope, which is missing

    with pytest.raises(InsufficientScopeError):
        validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID, required_scopes=required)

    mock_hasher.assert_called_once() # Ensure hash verification was performed before scope check
    mock_audit.assert_called_with(
        event_type='API_KEY_AUTHORIZATION_FAILED',
        tenant_id=VALID_TENANT_ID,
        user_id=VALID_USER_ID,
        details=f"Key {VALID_KEY_ID} lacks required scopes. Needed: {required}, Has: {set(granted_scopes)}",
        status='FAILURE',
        target_resource_id=str(VALID_KEY_ID),
        target_resource_type='APIKey'
    )

def test_validate_api_key_empty_scopes_required(mock_db_lookup, mock_hasher, mock_audit):
    """Test success when key is valid and required scopes is an empty set."""
    mock_record = MockAPIKeyRecordFromDB(
        id=VALID_KEY_ID, tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID,
        key_prefix=VALID_PREFIX, hashed_key=VALID_HASHED_KEY,
        scopes=VALID_SCOPES, expires_at=None, is_active=True,
        deleted_at=None, last_used_at=None
    )
    mock_db_lookup.return_value = mock_record
    mock_hasher.return_value = True

    validated_key = validate_api_key(VALID_KEY_STRING, VALID_TENANT_ID, required_scopes=set())

    assert isinstance(validated_key, ValidatedAPIKey)
    mock_audit.assert_called_with(event_type='API_KEY_VALIDATION_SUCCESS', status='SUCCESS', tenant_id=VALID_TENANT_ID, user_id=VALID_USER_ID, target_resource_id=str(VALID_KEY_ID), target_resource_type='APIKey', details=f"API key validated successfully: {VALID_KEY_ID}") 