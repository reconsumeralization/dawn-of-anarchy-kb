import logging
from typing import Optional, Dict, Any, Callable, Coroutine
from uuid import UUID
from fastapi import Request, Depends, HTTPException
import functools
import inspect
import time

from src.models.audit_log import AuditLogEntryCreate, AuditLogStatus
from src.audit.events import AuditEventType
# from src.services import audit_service # Hypothetical service to persist logs
# from src.dependencies import get_request_context # Hypothetical dep to get context

logger = logging.getLogger(__name__)

# --- Mock Service/Context ---
class MockAuditService:
    async def create_log_entry(self, log_entry: AuditLogEntryCreate):
        # In a real app, this sends the log to the chosen storage (DB, ELK, etc.)
        # Use background tasks for performance if writing to DB directly
        log_dict = log_entry.model_dump(mode='json', exclude_none=True) # Pydantic v2
        logger.info(f"[AUDIT LOG MOCK] Recording event: {log_dict}")
        # print(f"AUDIT: {log_dict}") # Or print for simple visibility
        pass
audit_service = MockAuditService()

class RequestContext:
    tenant_id: Optional[UUID] = None
    user_id: Optional[UUID] = None
    actor_info: Optional[str] = None
    source_ip: Optional[str] = None
    trace_id: Optional[str] = None

async def get_request_context(request: Optional[Request] = None) -> RequestContext:
    ctx = RequestContext()
    if request:
        ctx.source_ip = request.client.host if request.client else None
        # Assumes user/tenant are attached to state by earlier middleware
        ctx.tenant_id = getattr(request.state, 'tenant_id', None)
        user = getattr(request.state, 'user', None)
        if user:
            ctx.user_id = getattr(user, 'id', None)
            # Try email first, then username, then ID as actor info
            ctx.actor_info = getattr(user, 'email', getattr(user, 'username', str(ctx.user_id) if ctx.user_id else None))
        else:
            # Handle system actions or unauthenticated access
            # Could check for API key info in request.state etc.
             ctx.actor_info = "system/unauthenticated" 
        # Get trace ID (e.g., from headers if using OpenTelemetry)
        ctx.trace_id = request.headers.get('x-request-id') or request.headers.get('x-trace-id')
    else:
        # Context for background tasks - needs careful propagation
        ctx.actor_info = "background_task"
        # TODO: Propagate tenant_id, user_id, trace_id into background tasks
    return ctx
# --- End Mock --- 

async def log_audit_event(
    event_type: AuditEventType,
    status: AuditLogStatus,
    request: Optional[Request] = None, # Optional Request for context
    tenant_id_override: Optional[UUID] = None, # Explicit overrides if needed
    user_id_override: Optional[UUID] = None,
    actor_info_override: Optional[str] = None,
    target_resource_type: Optional[str] = None,
    target_resource_id: Optional[str] = None,
    old_value: Optional[Dict[str, Any]] = None,
    new_value: Optional[Dict[str, Any]] = None,
    details: Optional[str] = None,
    failure_reason: Optional[str] = None
):
    """
    Core function to create and persist an audit log entry.
    Gathers context automatically from the request where possible.
    Uses overrides if provided (e.g., for background tasks).
    """
    # 1. Get context (IP, User, Tenant, Trace ID)
    # Use try/except in case context retrieval fails
    try:
        req_context = await get_request_context(request)
    except Exception as e:
        logger.error(f"Failed to get request context for audit logging: {e}", exc_info=True)
        req_context = RequestContext() # Use empty context

    # 2. Prepare log entry data, using overrides if provided
    log_data = {
        "event_type": event_type,
        "status": status,
        "tenant_id": tenant_id_override if tenant_id_override is not None else req_context.tenant_id,
        "user_id": user_id_override if user_id_override is not None else req_context.user_id,
        "actor_info": actor_info_override if actor_info_override is not None else req_context.actor_info,
        "source_ip": req_context.source_ip, # Don't typically override IP
        "trace_id": req_context.trace_id, # Don't typically override trace_id
        "target_resource_type": target_resource_type,
        "target_resource_id": target_resource_id,
        "old_value": old_value,
        "new_value": new_value,
        "details": details,
        "failure_reason": failure_reason,
    }

    try:
        # 3. Create Pydantic model for validation
        log_entry = AuditLogEntryCreate(**log_data)
        
        # 4. Persist using the audit service (potentially in background)
        # Consider using BackgroundTasks from FastAPI for non-critical logs
        await audit_service.create_log_entry(log_entry)
        
    except Exception as e:
        # Critical: Log the failure to record the audit event itself!
        logger.exception(f"CRITICAL: Failed to record audit log entry! Event: {event_type.value}, Status: {status.value}, Error: {e}")
        # Depending on policy, might raise error, try fallback logging, etc.

# --- Audit Log Decorator --- 

def audit_log_action(event_type: AuditEventType, target_resource_type: Optional[str] = None):
    """
    Decorator to automatically log an audit event for a function call.
    Logs success/failure and attempts to extract context.

    Args:
        event_type: The AuditEventType to log.
        target_resource_type: The type of resource being acted upon (e.g., 'Product').
    """
    def decorator(func: Callable[..., Coroutine]):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time() # For potential duration logging
            request_object: Optional[Request] = None
            tenant_id_from_args: Optional[UUID] = None
            user_id_from_args: Optional[UUID] = None # Less likely to be passed directly
            target_id_from_args: Optional[Any] = None
            failure_reason: Optional[str] = None
            status: AuditLogStatus = AuditLogStatus.SUCCESS # Assume success initially
            result: Any = None
            
            # --- Attempt to extract context from arguments --- 
            # 1. Find Request object
            if 'request' in kwargs and isinstance(kwargs['request'], Request):
                request_object = kwargs['request']
            else:
                for arg in args:
                    if isinstance(arg, Request):
                        request_object = arg
                        break
            
            # 2. Find common ID names (tenant_id, user_id, resource IDs)
            sig = inspect.signature(func)
            bound_args = sig.bind_partial(*args, **kwargs).arguments
            
            tenant_id_from_args = bound_args.get('tenant_id')
            # Try common variations for target ID
            target_id_from_args = bound_args.get('id') or bound_args.get(f'{target_resource_type.lower()}_id' if target_resource_type else 'resource_id') or bound_args.get('entity_id')
            # You might need more sophisticated logic based on function signature or conventions

            try:
                # Execute the decorated function
                result = await func(*args, **kwargs)
                # If function returns a resource, potentially capture it as new_value (careful with size)
                # new_value = result.dict() if hasattr(result, 'dict') else None 
                
            except HTTPException as http_exc: # Capture FastAPI HTTP exceptions
                status = AuditLogStatus.FAILURE
                failure_reason = f"HTTPException: Status={http_exc.status_code}, Detail={http_exc.detail}"
                logger.warning(f"Audit decorated function {func.__name__} failed with HTTPException: {failure_reason}")
                raise # Re-raise the exception
            except Exception as e:
                status = AuditLogStatus.FAILURE
                failure_reason = f"Unhandled Exception: {type(e).__name__}: {e}"
                logger.error(f"Audit decorated function {func.__name__} failed with unhandled Exception: {e}", exc_info=True)
                raise # Re-raise the exception
            finally:
                # --- Log the audit event --- 
                duration = time.time() - start_time
                details = f"Action executed in {duration:.4f}s."
                
                # Combine extracted/overridden context
                await log_audit_event(
                    request=request_object,
                    event_type=event_type,
                    status=status,
                    tenant_id_override=tenant_id_from_args, # Use ID found in args if available
                    # user_id_override can be added if found similarly
                    target_resource_type=target_resource_type,
                    target_resource_id=target_id_from_args,
                    details=details,
                    failure_reason=failure_reason
                    # old/new values are hard to get automatically in a generic decorator
                )
            return result
        return wrapper
    return decorator

# --- Implementation Strategy Notes ---
#
# 1. Decorators:
#    - Pros: Keeps audit logic separate from business logic. Can be applied easily.
#    - Cons: Can be harder to get detailed context (e.g., specific failure reasons, old/new values) 
#            without complex introspection or passing extra args. Might log too much/too little.
#    - Example: `@audit_log_action(event_type=AuditEventType.PRODUCT_UPDATE)`
#
# 2. Explicit Calls:
#    - Pros: Full control over when logs are generated and what data is included (precise old/new values, failure reasons).
#    - Cons: Clutters business logic code. Risk of developers forgetting to add logs.
#    - Example: `await log_audit_event(event_type=..., status=..., target_resource_id=...)`
#
# 3. Middleware:
#    - Pros: Good for capturing request-level events (login success/failure based on response status).
#    - Cons: Limited visibility into business logic outcomes or specific data changes.
#
# Recommended Approach: Combination - Use explicit calls for critical business logic (CRUD, permission changes, login failures with reasons) 
# where detailed context is vital. Consider decorators for simpler, repetitive actions if context requirements are low. Use middleware 
# for broad request/response level events if needed.
# The `log_audit_event` function provides the core mechanism for explicit calls. 