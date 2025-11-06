import pytest
from unittest.mock import patch, MagicMock, call
from uuid import uuid4, UUID
from datetime import datetime, timedelta, timezone

# Assume the SessionManager and related classes/exceptions are in this module
# We will mock its dependencies like storage, time, config, audit logger
# Since the module doesn't exist, these tests DEFINE its expected behavior
# from src.sessions.session_manager import SessionManager, SessionData, InvalidSessionError, MaxSessionsExceededError
# from src.config.settings import settings # For mocking config values
# from src.lib.audit_logger import audit_log # For mocking audit calls
# from src.lib.localization import _ # For mocking localization


# --- Mocked Classes/Data Structures (Needed because originals don't exist) ---

class MockSessionData:
    """Mimics the structure of data returned for a valid session."""
    def __init__(self, session_id, user_id, tenant_id, created_at, expires_at, last_accessed_at, ip_address=None, user_agent=None, session_data=None):
        self.session_id = session_id
        self.user_id = user_id
        self.tenant_id = tenant_id
        self.created_at = created_at
        self.expires_at = expires_at
        self.last_accessed_at = last_accessed_at
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.session_data = session_data or {} # e.g., {'roles': ['admin']}

# --- Mock Exceptions (Needed because originals don't exist) ---

class MockInvalidSessionError(Exception):
    pass

class MockMaxSessionsExceededError(Exception):
    pass

# --- Fixtures ---

@pytest.fixture
def mock_storage():
    """Mocks the underlying storage (e.g., Redis client or DB interface)."""
    # Using a simple dict to simulate key-value storage for tests
    # Key: session_id, Value: Serialized MockSessionData (or just the object)
    return MagicMock(storage_data={})

@pytest.fixture
def mock_settings():
    """Mocks application settings related to sessions."""
    mock = MagicMock()
    mock.auth.access_token_expire_minutes = 30 # Absolute expiry
    mock.session.idle_timeout_minutes = 15   # Idle expiry
    mock.session.max_concurrent_per_user = 5 # Concurrency limit
    return mock

@pytest.fixture
def mock_audit_logger():
    """Mocks the audit logging function."""
    return MagicMock()

@pytest.fixture
def mock_localization():
    """Mocks the localization function `_`."""
    # Simple mock: returns the input string prefixed
    return MagicMock(side_effect=lambda s: f"localized_{s}")

@pytest.fixture
def manager(mock_storage, mock_settings, mock_audit_logger, mock_localization):
    """Fixture to create SessionManager instance with mocked dependencies."""
    # Patch the dependencies *within the assumed location* of SessionManager
    # This requires knowing where SessionManager imports its dependencies from
    with patch('src.sessions.session_manager.storage', mock_storage), \
         patch('src.sessions.session_manager.settings', mock_settings), \
         patch('src.sessions.session_manager.audit_log', mock_audit_logger), \
         patch('src.sessions.session_manager._', mock_localization), \
         patch('src.sessions.session_manager.uuid4', side_effect=[uuid4() for _ in range(10)]):
        # Dynamically import AFTER patching dependencies
        # Assuming SessionManager exists and can be imported after patching
        try:
            from src.sessions.session_manager import SessionManager
            # We also need to ensure the mocked exceptions are used if SessionManager raises them
            SessionManager.InvalidSessionError = MockInvalidSessionError
            SessionManager.MaxSessionsExceededError = MockMaxSessionsExceededError
            manager_instance = SessionManager()
        except ModuleNotFoundError:
            # If the actual module doesn't exist yet, create a mock manager
            manager_instance = MagicMock()
            manager_instance.InvalidSessionError = MockInvalidSessionError
            manager_instance.MaxSessionsExceededError = MockMaxSessionsExceededError
        return manager_instance


# --- Test Cases ---

# == Session Creation ==

@patch('src.sessions.session_manager.datetime', wraps=datetime)
def test_create_session_success(mock_dt, manager, mock_storage, mock_settings, mock_audit_logger):
    """Test successful session creation with basic info."""
    fixed_now = datetime(2023, 10, 27, 12, 0, 0, tzinfo=timezone.utc)
    mock_dt.now.return_value = fixed_now
    user_id = uuid4()
    tenant_id = uuid4()
    ip_address = "192.168.1.100"
    user_agent = "TestAgent/1.0"
    roles = ["user"]

    # Assume storage returns None initially for count, then success on store
    mock_storage.get_user_session_count.return_value = 0
    mock_storage.store_session.return_value = True

    session_id = manager.create_session(user_id, tenant_id, ip_address=ip_address, user_agent=user_agent, roles=roles)

    assert isinstance(session_id, str)
    assert len(session_id) > 10 # Check it looks like a session ID

    # Verify storage interaction
    assert mock_storage.get_user_session_count.call_count == 1
    mock_storage.get_user_session_count.assert_called_once_with(user_id, tenant_id)

    assert mock_storage.store_session.call_count == 1
    args, kwargs = mock_storage.store_session.call_args
    stored_session_id, stored_data = args
    assert stored_session_id == session_id
    assert stored_data.user_id == user_id
    assert stored_data.tenant_id == tenant_id
    assert stored_data.ip_address == ip_address
    assert stored_data.user_agent == user_agent
    assert stored_data.session_data == {"roles": roles}
    assert stored_data.created_at == fixed_now
    assert stored_data.last_accessed_at == fixed_now
    expected_expiry = fixed_now + timedelta(minutes=mock_settings.auth.access_token_expire_minutes)
    assert stored_data.expires_at == expected_expiry

    # Verify audit log
    mock_audit_logger.assert_called_once_with(
        event_type='SESSION_CREATE',
        user_id=user_id,
        tenant_id=tenant_id,
        details=f"Session created: {session_id}",
        status='SUCCESS',
        source_ip=ip_address,
        # target_resource_id=session_id, # Optional
        # target_resource_type='Session', # Optional
    )

@patch('src.sessions.session_manager.datetime', wraps=datetime)
def test_create_session_no_device_info(mock_dt, manager, mock_storage, mock_settings):
    """Test session creation without IP/UserAgent."""
    fixed_now = datetime(2023, 10, 27, 12, 0, 0, tzinfo=timezone.utc)
    mock_dt.now.return_value = fixed_now
    user_id = uuid4()
    tenant_id = uuid4()
    mock_storage.get_user_session_count.return_value = 0
    mock_storage.store_session.return_value = True

    session_id = manager.create_session(user_id, tenant_id)

    assert mock_storage.store_session.call_count == 1
    args, kwargs = mock_storage.store_session.call_args
    stored_data = args[1]
    assert stored_data.ip_address is None
    assert stored_data.user_agent is None

def test_create_session_exceeds_concurrency_limit(manager, mock_storage, mock_settings, mock_audit_logger):
    """Test session creation fails when concurrency limit is reached."""
    user_id = uuid4()
    tenant_id = uuid4()
    ip_address = "192.168.1.101"
    mock_storage.get_user_session_count.return_value = mock_settings.session.max_concurrent_per_user

    with pytest.raises(MockMaxSessionsExceededError): # Use the mocked exception
        manager.create_session(user_id, tenant_id, ip_address=ip_address)

    # Verify audit log for failure
    mock_audit_logger.assert_called_once_with(
        event_type='SESSION_CREATE_FAILED',
        user_id=user_id,
        tenant_id=tenant_id,
        details=f"Concurrency limit ({mock_settings.session.max_concurrent_per_user}) reached.",
        status='FAILURE',
        source_ip=ip_address
    )
    mock_storage.store_session.assert_not_called()

# == Session Validation ==

@patch('src.sessions.session_manager.datetime', wraps=datetime)
def test_validate_session_success(mock_dt, manager, mock_storage, mock_settings):
    """Test validation of an active, valid session."""
    fixed_now = datetime(2023, 10, 27, 12, 10, 0, tzinfo=timezone.utc) # Time passes
    mock_dt.now.return_value = fixed_now
    user_id = uuid4()
    tenant_id = uuid4()
    session_id = "valid_session_123"
    created = fixed_now - timedelta(minutes=10)
    last_accessed = fixed_now - timedelta(minutes=2)
    expires = fixed_now + timedelta(minutes=mock_settings.auth.access_token_expire_minutes - 10)

    session_data = MockSessionData(
        session_id=session_id, user_id=user_id, tenant_id=tenant_id,
        created_at=created, expires_at=expires, last_accessed_at=last_accessed,
        ip_address="1.1.1.1", session_data={"roles": ["member"]}
    )
    mock_storage.retrieve_session.return_value = session_data

    validated_data = manager.validate_session(session_id)

    assert validated_data is not None
    assert validated_data.session_id == session_id
    assert validated_data.user_id == user_id
    assert validated_data.tenant_id == tenant_id
    assert validated_data.session_data == {"roles": ["member"]}

    mock_storage.retrieve_session.assert_called_once_with(session_id)
    # Verify last_accessed_at was updated
    assert mock_storage.update_session_last_accessed.call_count == 1
    update_args, _ = mock_storage.update_session_last_accessed.call_args
    assert update_args[0] == session_id
    assert update_args[1] == fixed_now


def test_validate_session_not_found(manager, mock_storage, mock_audit_logger):
    """Test validation fails for a non-existent session ID."""
    session_id = "non_existent_id"
    mock_storage.retrieve_session.return_value = None

    with pytest.raises(MockInvalidSessionError, match="Session not found"):
        manager.validate_session(session_id)

    mock_storage.retrieve_session.assert_called_once_with(session_id)
    mock_storage.update_session_last_accessed.assert_not_called()
    # No audit log expected here unless specifically required for attempts

def test_validate_session_malformed_id(manager, mock_storage):
    """Test validation fails for a malformed session ID (e.g., too short)."""
    # This depends on SessionManager having input validation
    # Assuming it raises InvalidSessionError directly or via retrieve_session mock config
    session_id = "short"
    mock_storage.retrieve_session.side_effect = MockInvalidSessionError("Malformed ID") # Simulate storage layer check

    with pytest.raises(MockInvalidSessionError, match="Malformed ID"):
         manager.validate_session(session_id)

    # Or, if validation is purely in SessionManager before hitting storage:
    # with pytest.raises(MockInvalidSessionError, match="Malformed session ID"):
    #      manager.validate_session(session_id)
    # mock_storage.retrieve_session.assert_not_called()


@patch('src.sessions.session_manager.datetime', wraps=datetime)
def test_validate_session_expired_absolute(mock_dt, manager, mock_storage, mock_audit_logger):
    """Test validation fails for a session past its absolute expiry."""
    fixed_now = datetime(2023, 10, 27, 12, 35, 0, tzinfo=timezone.utc) # Past expiry
    mock_dt.now.return_value = fixed_now
    user_id = uuid4()
    tenant_id = uuid4()
    session_id = "expired_session_abs"
    created = fixed_now - timedelta(minutes=35)
    last_accessed = fixed_now - timedelta(minutes=5)
    expires = fixed_now - timedelta(minutes=5) # Absolute expiry was 5 mins ago

    session_data = MockSessionData(
        session_id=session_id, user_id=user_id, tenant_id=tenant_id,
        created_at=created, expires_at=expires, last_accessed_at=last_accessed
    )
    mock_storage.retrieve_session.return_value = session_data

    with pytest.raises(MockInvalidSessionError, match="Session expired"):
        manager.validate_session(session_id)

    mock_storage.retrieve_session.assert_called_once_with(session_id)
    mock_storage.delete_session.assert_called_once_with(session_id) # Expired sessions should be cleaned up
    mock_storage.update_session_last_accessed.assert_not_called()
    mock_audit_logger.assert_called_once_with(
        event_type='SESSION_EXPIRED',
        user_id=user_id,
        tenant_id=tenant_id,
        details=f"Session expired (absolute): {session_id}",
        status='INFO',
        target_resource_id=session_id,
        target_resource_type='Session'
    )

@patch('src.sessions.session_manager.datetime', wraps=datetime)
def test_validate_session_expired_idle(mock_dt, manager, mock_storage, mock_settings, mock_audit_logger):
    """Test validation fails for a session past its idle timeout."""
    idle_minutes = mock_settings.session.idle_timeout_minutes
    fixed_now = datetime(2023, 10, 27, 12, 30, 0, tzinfo=timezone.utc)
    mock_dt.now.return_value = fixed_now
    user_id = uuid4()
    tenant_id = uuid4()
    session_id = "expired_session_idle"
    created = fixed_now - timedelta(minutes=30)
    # Last accessed just over idle timeout ago
    last_accessed = fixed_now - timedelta(minutes=idle_minutes, seconds=1)
    # Absolute expiry is still in the future
    expires = fixed_now + timedelta(minutes=5)

    session_data = MockSessionData(
        session_id=session_id, user_id=user_id, tenant_id=tenant_id,
        created_at=created, expires_at=expires, last_accessed_at=last_accessed
    )
    mock_storage.retrieve_session.return_value = session_data

    with pytest.raises(MockInvalidSessionError, match="Session expired"):
        manager.validate_session(session_id)

    mock_storage.retrieve_session.assert_called_once_with(session_id)
    mock_storage.delete_session.assert_called_once_with(session_id) # Expired sessions should be cleaned up
    mock_storage.update_session_last_accessed.assert_not_called()
    mock_audit_logger.assert_called_once_with(
        event_type='SESSION_EXPIRED',
        user_id=user_id,
        tenant_id=tenant_id,
        details=f"Session expired (idle): {session_id}",
        status='INFO',
        target_resource_id=session_id,
        target_resource_type='Session'
    )

# Assume validate_session also checks tenant, although this might be done earlier in middleware
@patch('src.sessions.session_manager.datetime', wraps=datetime)
def test_validate_session_wrong_tenant(mock_dt, manager, mock_storage, mock_settings):
    """Test validation if tenant context doesn't match (if checked here)."""
    fixed_now = datetime(2023, 10, 27, 12, 10, 0, tzinfo=timezone.utc)
    mock_dt.now.return_value = fixed_now
    user_id = uuid4()
    tenant_id_session = uuid4() # Tenant stored in session
    tenant_id_context = uuid4() # Current request tenant context
    session_id = "wrong_tenant_session"
    created = fixed_now - timedelta(minutes=10)
    last_accessed = fixed_now - timedelta(minutes=2)
    expires = fixed_now + timedelta(minutes=mock_settings.auth.access_token_expire_minutes - 10)

    session_data = MockSessionData(
        session_id=session_id, user_id=user_id, tenant_id=tenant_id_session,
        created_at=created, expires_at=expires, last_accessed_at=last_accessed
    )
    mock_storage.retrieve_session.return_value = session_data

    # How tenant context is passed needs definition. Assume an arg for now.
    # Or maybe tenant check is outside SessionManager
    with pytest.raises(MockInvalidSessionError, match="Tenant mismatch"):
        manager.validate_session(session_id, current_tenant_id=tenant_id_context)

    mock_storage.retrieve_session.assert_called_once_with(session_id)
    mock_storage.update_session_last_accessed.assert_not_called()


# == Session Data Storage & Retrieval ==

def test_get_session_data_success(manager, mock_storage):
    """Test retrieving session data directly without validation side effects."""
    user_id = uuid4()
    tenant_id = uuid4()
    session_id = "get_data_session"
    created = datetime.now(timezone.utc) - timedelta(minutes=5)
    expires = datetime.now(timezone.utc) + timedelta(minutes=25)
    last_accessed = created

    session_data = MockSessionData(
        session_id=session_id, user_id=user_id, tenant_id=tenant_id,
        created_at=created, expires_at=expires, last_accessed_at=last_accessed,
        session_data={"roles": ["admin"], "prefs": {"theme": "dark"}}
    )
    mock_storage.retrieve_session.return_value = session_data

    retrieved_data = manager.get_session_data(session_id)

    assert retrieved_data is not None
    assert retrieved_data.session_id == session_id
    assert retrieved_data.user_id == user_id
    assert retrieved_data.session_data == {"roles": ["admin"], "prefs": {"theme": "dark"}}
    mock_storage.retrieve_session.assert_called_once_with(session_id)
    # IMPORTANT: Ensure last_accessed was NOT updated
    mock_storage.update_session_last_accessed.assert_not_called()

def test_get_session_data_not_found(manager, mock_storage):
    """Test retrieving non-existent session data returns None."""
    session_id = "not_found_get"
    mock_storage.retrieve_session.return_value = None

    retrieved_data = manager.get_session_data(session_id)

    assert retrieved_data is None
    mock_storage.retrieve_session.assert_called_once_with(session_id)
    mock_storage.update_session_last_accessed.assert_not_called()

# == Session Invalidation ==

def test_invalidate_session_success(manager, mock_storage, mock_audit_logger):
    """Test invalidating a single session."""
    session_id = "invalidate_me"
    user_id = uuid4()
    tenant_id = uuid4()

    # Need to return data so audit log can get user/tenant IDs
    session_data = MockSessionData(
        session_id=session_id, user_id=user_id, tenant_id=tenant_id,
        created_at=datetime.now(tz=timezone.utc), expires_at=datetime.now(tz=timezone.utc)+timedelta(hours=1), last_accessed_at=datetime.now(tz=timezone.utc)
    )
    mock_storage.retrieve_session.return_value = session_data # Simulate finding it before deleting

    manager.invalidate_session(session_id)

    mock_storage.retrieve_session.assert_called_once_with(session_id) # Check if exists first
    mock_storage.delete_session.assert_called_once_with(session_id)
    mock_audit_logger.assert_called_once_with(
        event_type='SESSION_INVALIDATE',
        user_id=user_id, # Assuming retrieved before delete for audit
        tenant_id=tenant_id,
        details=f"Session invalidated: {session_id}",
        status='SUCCESS',
        target_resource_id=session_id,
        target_resource_type='Session'
        # acting_user_id might be needed if an admin invalidates another user
    )

def test_invalidate_session_not_found(manager, mock_storage, mock_audit_logger):
    """Test invalidating a non-existent session (should likely be idempotent)."""
    session_id = "invalidate_not_found"
    mock_storage.retrieve_session.return_value = None # Simulate not found

    # Should not raise an error
    manager.invalidate_session(session_id)

    mock_storage.retrieve_session.assert_called_once_with(session_id)
    mock_storage.delete_session.assert_not_called() # Or called, depends on impl.
    mock_audit_logger.assert_not_called() # Or logged as INFO attempt? Depends.

def test_invalidate_user_sessions(manager, mock_storage, mock_audit_logger):
    """Test invalidating all sessions for a specific user in a tenant."""
    user_id = uuid4()
    tenant_id = uuid4()
    sessions_to_delete = ["user_session_1", "user_session_2"]
    mock_storage.get_session_ids_for_user.return_value = sessions_to_delete

    manager.invalidate_user_sessions(user_id, tenant_id)

    mock_storage.get_session_ids_for_user.assert_called_once_with(user_id, tenant_id)
    # Check delete was called for each session
    expected_calls = [call(sid) for sid in sessions_to_delete]
    mock_storage.delete_session.assert_has_calls(expected_calls, any_order=True)
    assert mock_storage.delete_session.call_count == len(sessions_to_delete)

    mock_audit_logger.assert_called_once_with(
        event_type='SESSION_INVALIDATE_USER',
        user_id=user_id,
        tenant_id=tenant_id,
        details=f"Invalidated all sessions ({len(sessions_to_delete)}) for user.",
        status='SUCCESS',
        target_resource_id=str(user_id),
        target_resource_type='UserSessions'
    )

def test_invalidate_tenant_sessions(manager, mock_storage, mock_audit_logger):
    """Test invalidating all sessions for a specific tenant."""
    tenant_id = uuid4()
    sessions_to_delete = ["tenant_sess_a", "tenant_sess_b", "tenant_sess_c"]
    mock_storage.get_session_ids_for_tenant.return_value = sessions_to_delete

    manager.invalidate_tenant_sessions(tenant_id)

    mock_storage.get_session_ids_for_tenant.assert_called_once_with(tenant_id)
    expected_calls = [call(sid) for sid in sessions_to_delete]
    mock_storage.delete_session.assert_has_calls(expected_calls, any_order=True)
    assert mock_storage.delete_session.call_count == len(sessions_to_delete)

    mock_audit_logger.assert_called_once_with(
        event_type='SESSION_INVALIDATE_TENANT',
        tenant_id=tenant_id,
        details=f"Invalidated all sessions ({len(sessions_to_delete)}) for tenant.",
        status='SUCCESS',
        target_resource_id=str(tenant_id),
        target_resource_type='TenantSessions'
        # user_id might be the admin performing the action
    )


# == Localization ==

def test_validate_session_error_message_localization(manager, mock_storage, mock_localization):
    """Verify error messages use the localization function."""
    session_id = "not_found_locale_test"
    mock_storage.retrieve_session.return_value = None

    with pytest.raises(MockInvalidSessionError) as excinfo:
        manager.validate_session(session_id)

    # Check if the expected raw string was passed to the mock `_` function
    mock_localization.assert_called_with("Session not found")
    # Check if the actual exception message is the "localized" version
    assert str(excinfo.value) == "localized_Session not found"


# == Parameterization Example ==

@pytest.mark.parametrize(
    "session_id_input, expected_exception_match",
    [
        ("short", "Malformed session ID"),
        ("", "Malformed session ID"),
        (None, "Session ID cannot be None"), # Assuming manager handles None
        ("session_id_with_invalid_chars!@#", "Malformed session ID"),
    ]
)
def test_validate_session_malformed_ids_parameterized(manager, session_id_input, expected_exception_match):
    """Test various malformed session IDs using parameterization."""
    # This test assumes input validation happens *before* hitting storage
    with patch.object(manager.storage, 'retrieve_session') as mock_retrieve:
         with pytest.raises(MockInvalidSessionError, match=expected_exception_match):
             manager.validate_session(session_id_input)
         mock_retrieve.assert_not_called() # Should fail before storage lookup

# TODO: Add tests for concurrency aspects if SessionManager uses locks
# TODO: Add more parameterization for expiry edge cases (e.g., exactly at expiry time)
# TODO: Test interaction with CSRF tokens if managed by SessionManager

