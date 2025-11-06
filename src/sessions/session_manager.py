import logging
from uuid import uuid4, UUID
from datetime import datetime, timedelta, timezone
from typing import Optional, Any, Dict, List

from pydantic import BaseModel, Field

# --- Placeholder Dependencies (Assume these exist and are configured) ---

# Placeholder for storage interaction (e.g., Redis client, DB session)
class MockSessionStorage:
    # In a real scenario, this class would wrap Redis/DB interactions
    def __init__(self):
        self._storage = {}

    def store_session(self, session_id: str, data: 'SessionData') -> bool:
        # Simulate storing serialized data
        self._storage[session_id] = data.dict() # Store as dict for simulation
        logger.debug(f"Stored session: {session_id}")
        return True

    def retrieve_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        data = self._storage.get(session_id)
        logger.debug(f"Retrieved session {session_id}: Found={data is not None}")
        return data

    def delete_session(self, session_id: str) -> bool:
        if session_id in self._storage:
            del self._storage[session_id]
            logger.debug(f"Deleted session: {session_id}")
            return True
        logger.debug(f"Attempted to delete non-existent session: {session_id}")
        return False

    def update_session_last_accessed(self, session_id: str, timestamp: datetime) -> bool:
        if session_id in self._storage:
            self._storage[session_id]['last_accessed_at'] = timestamp
            logger.debug(f"Updated last_accessed for session: {session_id}")
            return True
        return False

    def get_user_session_count(self, user_id: UUID, tenant_id: UUID) -> int:
        count = sum(1 for session in self._storage.values() if session['user_id'] == user_id and session['tenant_id'] == tenant_id)
        logger.debug(f"Session count for user {user_id} in tenant {tenant_id}: {count}")
        return count

    def get_session_ids_for_user(self, user_id: UUID, tenant_id: UUID) -> List[str]:
        ids = [sid for sid, session in self._storage.items() if session['user_id'] == user_id and session['tenant_id'] == tenant_id]
        logger.debug(f"Session IDs for user {user_id} in tenant {tenant_id}: {ids}")
        return ids

    def get_session_ids_for_tenant(self, tenant_id: UUID) -> List[str]:
        ids = [sid for sid, session in self._storage.items() if session['tenant_id'] == tenant_id]
        logger.debug(f"Session IDs for tenant {tenant_id}: {ids}")
        return ids

storage = MockSessionStorage() # Instantiate placeholder storage

# Placeholder for settings
class MockSessionSettings:
    idle_timeout_minutes: int = 15
    max_concurrent_per_user: int = 5

class MockAuthSettings:
    access_token_expire_minutes: int = 30

class MockSettings:
    session = MockSessionSettings()
    auth = MockAuthSettings()

settings = MockSettings() # Instantiate placeholder settings

# Placeholder for audit logger
def audit_log(**kwargs):
    log_level = logging.WARNING if kwargs.get('status') == 'FAILURE' else logging.INFO
    # Ensure logger is available - might need getLogger if not top level
    logging.getLogger(__name__).log(log_level, f"AUDIT (SessionManager): {kwargs}")

# Placeholder for localization
def _(text: str) -> str:
    return f"localized_{text}"

# --- Data Model (Should match definition used in tests) ---
class SessionData(BaseModel):
    """Internal representation of session data stored.""" 
    session_id: str
    user_id: UUID
    tenant_id: UUID
    created_at: datetime
    expires_at: datetime # Absolute expiry
    last_accessed_at: datetime
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    session_data: Dict[str, Any] = Field(default_factory=dict) # e.g., roles

# --- Exceptions --- (Should match definitions used in tests)
class InvalidSessionError(Exception):
    pass

class MaxSessionsExceededError(Exception):
    pass

# --- Session Manager Implementation ---

logger = logging.getLogger(__name__)

class SessionManager:
    """Manages user sessions (creation, validation, invalidation).""" 

    # Expose exceptions for external use
    InvalidSessionError = InvalidSessionError
    MaxSessionsExceededError = MaxSessionsExceededError

    def __init__(self):
        # In a real app, dependencies (storage, settings, etc.) would be injected
        self.storage = storage
        self.settings = settings
        self.audit_log = audit_log
        self._ = _

    def _generate_session_id(self) -> str:
        """Generates a secure, unique session ID.""" 
        # uuid4 is generally sufficient for practical uniqueness
        return str(uuid4()).replace("-", "")

    def create_session(
        self,
        user_id: UUID,
        tenant_id: UUID,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        roles: Optional[List[str]] = None,
        # Add other relevant session data as needed
    ) -> str:
        """Creates a new session for a user.

        Raises:
            MaxSessionsExceededError: If user exceeds max concurrent sessions.
            RuntimeError: If storage fails.
        """ 
        # 1. Check concurrency limit
        current_sessions = self.storage.get_user_session_count(user_id, tenant_id)
        if current_sessions >= self.settings.session.max_concurrent_per_user:
            self.audit_log(
                event_type='SESSION_CREATE_FAILED',
                user_id=user_id,
                tenant_id=tenant_id,
                details=f"Concurrency limit ({self.settings.session.max_concurrent_per_user}) reached.",
                status='FAILURE',
                source_ip=ip_address
            )
            raise MaxSessionsExceededError(_("Maximum concurrent session limit reached."))

        # 2. Generate ID and timestamps
        session_id = self._generate_session_id()
        now = datetime.now(timezone.utc)
        absolute_expiry = now + timedelta(minutes=self.settings.auth.access_token_expire_minutes)

        # 3. Prepare session data
        session_payload: Dict[str, Any] = {}
        if roles:
            session_payload["roles"] = roles
        # Add other data to session_payload if needed

        session_record = SessionData(
            session_id=session_id,
            user_id=user_id,
            tenant_id=tenant_id,
            created_at=now,
            expires_at=absolute_expiry,
            last_accessed_at=now,
            ip_address=ip_address,
            user_agent=user_agent,
            session_data=session_payload
        )

        # 4. Store session
        try:
            stored = self.storage.store_session(session_id, session_record)
            if not stored:
                 raise RuntimeError("Failed to store session in backend.") # Or specific storage error
        except Exception as e:
            logger.exception(f"Failed to store session for user {user_id}")
            self.audit_log(
                event_type='SESSION_CREATE_FAILED',
                user_id=user_id,
                tenant_id=tenant_id,
                details=f"Storage error during session creation: {e}",
                status='FAILURE',
                source_ip=ip_address
            )
            raise RuntimeError(_("Could not create session due to storage error.")) from e

        # 5. Audit success
        self.audit_log(
            event_type='SESSION_CREATE',
            user_id=user_id,
            tenant_id=tenant_id,
            details=f"Session created: {session_id}",
            status='SUCCESS',
            source_ip=ip_address,
            target_resource_id=session_id,
            target_resource_type='Session'
        )

        return session_id

    def _validate_session_data(self, session_id: str, data: Dict[str, Any]) -> SessionData:
        """Internal helper to validate expiry and convert raw data to SessionData model.""" 
        try:
            # Re-hydrate the model for consistent access (optional if storage returns model)
            session = SessionData(**data)
        except Exception: # Catch Pydantic validation errors or others
             logger.warning(f"Could not parse stored session data for {session_id}", exc_info=True)
             raise InvalidSessionError(_("Invalid session data format."))

        now = datetime.now(timezone.utc)

        # Check absolute expiry
        if session.expires_at < now:
            logger.info(f"Session {session_id} expired (absolute). Exp: {session.expires_at}, Now: {now}")
            self.audit_log(
                event_type='SESSION_EXPIRED',
                user_id=session.user_id,
                tenant_id=session.tenant_id,
                details=f"Session expired (absolute): {session_id}",
                status='INFO',
                target_resource_id=session_id,
                target_resource_type='Session'
            )
            self.storage.delete_session(session_id) # Cleanup expired session
            raise InvalidSessionError(_("Session expired"))

        # Check idle expiry
        idle_timeout = timedelta(minutes=self.settings.session.idle_timeout_minutes)
        if session.last_accessed_at + idle_timeout < now:
            logger.info(f"Session {session_id} expired (idle). Last Access: {session.last_accessed_at}, Idle Timeout: {idle_timeout}, Now: {now}")
            self.audit_log(
                event_type='SESSION_EXPIRED',
                user_id=session.user_id,
                tenant_id=session.tenant_id,
                details=f"Session expired (idle): {session_id}",
                status='INFO',
                target_resource_id=session_id,
                target_resource_type='Session'
            )
            self.storage.delete_session(session_id) # Cleanup expired session
            raise InvalidSessionError(_("Session expired"))

        # Optionally add tenant check here if not handled by middleware earlier
        # if current_tenant_id and session.tenant_id != current_tenant_id:
        #      raise InvalidSessionError(_("Tenant mismatch"))

        return session

    def validate_session(self, session_id: str) -> SessionData:
        """Validates a session ID, checks expiry, and updates last accessed time.

        Raises:
            InvalidSessionError: If session is invalid, not found, or expired.
        """ 
        if not session_id:
             raise InvalidSessionError(_("Session ID cannot be None")) # Basic check

        # Input format validation (example - adjust as needed)
        if len(session_id) < 10: # Basic sanity check length
             raise InvalidSessionError(_("Malformed session ID"))

        raw_data = self.storage.retrieve_session(session_id)

        if raw_data is None:
            raise InvalidSessionError(_("Session not found"))

        # Validate expiry and format
        session_data = self._validate_session_data(session_id, raw_data)

        # Update last accessed time (after successful validation)
        try:
            self.storage.update_session_last_accessed(session_id, datetime.now(timezone.utc))
        except Exception:
             logger.exception(f"Failed to update last accessed time for session {session_id}")
             # Continue even if update fails, session is still valid for this request

        return session_data

    def get_session_data(self, session_id: str) -> Optional[SessionData]:
        """Retrieves session data without validating expiry or updating last accessed time.""" 
        if not session_id:
            return None

        raw_data = self.storage.retrieve_session(session_id)
        if raw_data:
            try:
                 # Still parse it to ensure consistent return type
                 return SessionData(**raw_data)
            except Exception:
                 logger.warning(f"Could not parse stored session data for {session_id} during get", exc_info=True)
                 return None # Treat unparseable data as missing
        return None

    def invalidate_session(self, session_id: str) -> None:
        """Invalidates (deletes) a single session.""" 
        # Retrieve first to get details for audit logging before deleting
        session_data = self.get_session_data(session_id)
        deleted = self.storage.delete_session(session_id)

        if deleted and session_data: # Log only if deletion happened and we have context
            self.audit_log(
                event_type='SESSION_INVALIDATE',
                user_id=session_data.user_id,
                tenant_id=session_data.tenant_id,
                details=f"Session invalidated: {session_id}",
                status='SUCCESS',
                target_resource_id=session_id,
                target_resource_type='Session'
                # acting_user_id = ... # ID of user/admin performing invalidation if applicable
            )
        elif not session_data:
            logger.info(f"Attempted to invalidate non-existent session: {session_id}")

    def invalidate_user_sessions(self, user_id: UUID, tenant_id: UUID) -> None:
        """Invalidates all sessions for a specific user within a tenant.""" 
        session_ids = self.storage.get_session_ids_for_user(user_id, tenant_id)
        count = 0
        for session_id in session_ids:
            if self.storage.delete_session(session_id):
                count += 1

        if count > 0:
            self.audit_log(
                event_type='SESSION_INVALIDATE_USER',
                user_id=user_id,
                tenant_id=tenant_id,
                details=f"Invalidated all sessions ({count}) for user.",
                status='SUCCESS',
                target_resource_id=str(user_id),
                target_resource_type='UserSessions'
            )
        logger.info(f"Invalidated {count} sessions for user {user_id} in tenant {tenant_id}")

    def invalidate_tenant_sessions(self, tenant_id: UUID) -> None:
        """Invalidates all sessions for an entire tenant.""" 
        session_ids = self.storage.get_session_ids_for_tenant(tenant_id)
        count = 0
        for session_id in session_ids:
             if self.storage.delete_session(session_id):
                 count += 1

        if count > 0:
             self.audit_log(
                event_type='SESSION_INVALIDATE_TENANT',
                tenant_id=tenant_id,
                details=f"Invalidated all sessions ({count}) for tenant.",
                status='SUCCESS',
                target_resource_id=str(tenant_id),
                target_resource_type='TenantSessions'
                # user_id=... # ID of admin performing action if applicable
            )
        logger.info(f"Invalidated {count} sessions for tenant {tenant_id}")

# Single instance potentially used across the application
# session_manager = SessionManager() 