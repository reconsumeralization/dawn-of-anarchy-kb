import logging
from uuid import UUID
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Response, BackgroundTasks

# --- Models & Dependencies ---
from src.models.webhook_subscription import (
    WebhookSubscriptionRead, WebhookSubscriptionCreate, WebhookSubscriptionUpdate, 
    WebhookSubscriptionReadWithSecret, WebhookStatus
)
# from src.models.auth import UserIdentity # Or your principal model
# from src.dependencies import get_current_active_user, get_db
# from sqlalchemy.orm import Session
# from src.services import webhook_service # Service for DB operations

# --- Mock Dependencies ---
class UserIdentity: tenant_id: UUID = UUID("00000000-0000-0000-0000-000000000000")
def get_current_active_user(): return UserIdentity()
class DBSession: pass
def get_db(): yield DBSession()
from datetime import datetime
from uuid import uuid4
class MockWebhookService:
    async def list_subscriptions(self, db: Any, tenant_id: UUID) -> List[WebhookSubscriptionRead]:
        return [WebhookSubscriptionRead(id=uuid4(), tenant_id=tenant_id, url="https://example.com/hook1", subscribed_events=["product.created"], status="active", created_at=datetime.now(), updated_at=datetime.now())]
    async def create_subscription(self, db: Any, tenant_id: UUID, subscription_in: WebhookSubscriptionCreate) -> WebhookSubscriptionReadWithSecret:
        # In real impl, generate secret here
        new_id = uuid4()
        secret = f"whsec_mock_{new_id.hex[:12]}"
        return WebhookSubscriptionReadWithSecret(**subscription_in.dict(), id=new_id, secret=secret, created_at=datetime.now(), updated_at=datetime.now())
    async def get_subscription(self, db: Any, tenant_id: UUID, subscription_id: UUID) -> Optional[WebhookSubscriptionRead]:
        if str(subscription_id).startswith("0000"): return None
        return WebhookSubscriptionRead(id=subscription_id, tenant_id=tenant_id, url="https://example.com/hook1", subscribed_events=["product.created"], status="active", created_at=datetime.now(), updated_at=datetime.now())
    async def update_subscription(self, db: Any, tenant_id: UUID, subscription_id: UUID, subscription_in: WebhookSubscriptionUpdate) -> Optional[WebhookSubscriptionRead]:
        existing = await self.get_subscription(db, tenant_id, subscription_id)
        if not existing: return None
        # Apply updates (mocked)
        existing.updated_at = datetime.now()
        update_data = subscription_in.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(existing, key, value)
        return existing
    async def delete_subscription(self, db: Any, tenant_id: UUID, subscription_id: UUID) -> bool:
        if str(subscription_id).startswith("0000"): return False
        return True
from typing import Any # For mock service type hints
webhook_service = MockWebhookService()
# --- End Mock Dependencies ---

logger = logging.getLogger(__name__)

# Suggestion: Scope webhook management under the tenant
# Option 1: /tenants/{tenant_id}/webhooks (Requires admin/correct tenant check)
# Option 2: /webhooks (Requires tenant context from auth)
# Option 3: /users/me/tenant/webhooks (Gets tenant from current user)
# Going with Option 3 style for this example, assuming tenant_id is easily accessible from current_user
router = APIRouter(
    prefix="/tenant/webhooks", # Base path related to the current user's tenant context
    tags=["Tenant Webhooks"],
    dependencies=[Depends(get_current_active_user)] # Ensure user is authenticated
)

@router.get("/", response_model=List[WebhookSubscriptionRead])
async def list_tenant_webhooks(
    db: DBSession = Depends(get_db),
    current_user: UserIdentity = Depends(get_current_active_user)
):
    """List all webhook subscriptions for the current user's tenant."""
    tenant_id = current_user.tenant_id
    logger.info(f"Listing webhooks for tenant {tenant_id}")
    subs = await webhook_service.list_subscriptions(db=db, tenant_id=tenant_id)
    return subs

@router.post("/", response_model=WebhookSubscriptionReadWithSecret, status_code=status.HTTP_201_CREATED)
async def create_tenant_webhook(
    subscription_in: WebhookSubscriptionCreate,
    db: DBSession = Depends(get_db),
    current_user: UserIdentity = Depends(get_current_active_user)
):
    """
    Create a new webhook subscription for the current user's tenant. 
    The signing secret is returned ONCE upon creation.
    """
    tenant_id = current_user.tenant_id
    logger.info(f"Creating webhook for tenant {tenant_id} for URL: {subscription_in.url}")
    # Ensure tenant_id in payload matches user's tenant context if needed
    if subscription_in.tenant_id != tenant_id:
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot create webhook for another tenant.")
        
    # Service layer should generate the secret and store it securely
    created_sub = await webhook_service.create_subscription(db=db, tenant_id=tenant_id, subscription_in=subscription_in)
    logger.info(f"Webhook {created_sub.id} created for tenant {tenant_id}")
    return created_sub # Returns model including the secret

@router.get("/{subscription_id}", response_model=WebhookSubscriptionRead)
async def get_tenant_webhook(
    subscription_id: UUID,
    db: DBSession = Depends(get_db),
    current_user: UserIdentity = Depends(get_current_active_user)
):
    """Get details of a specific webhook subscription for the current user's tenant."""
    tenant_id = current_user.tenant_id
    logger.debug(f"Getting webhook {subscription_id} for tenant {tenant_id}")
    sub = await webhook_service.get_subscription(db=db, tenant_id=tenant_id, subscription_id=subscription_id)
    if sub is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook subscription not found")
    return sub

@router.patch("/{subscription_id}", response_model=WebhookSubscriptionRead)
async def update_tenant_webhook(
    subscription_id: UUID,
    subscription_in: WebhookSubscriptionUpdate,
    db: DBSession = Depends(get_db),
    current_user: UserIdentity = Depends(get_current_active_user)
):
    """Update an existing webhook subscription for the current user's tenant."""
    tenant_id = current_user.tenant_id
    logger.info(f"Updating webhook {subscription_id} for tenant {tenant_id}")
    updated_sub = await webhook_service.update_subscription(
        db=db, tenant_id=tenant_id, subscription_id=subscription_id, subscription_in=subscription_in
    )
    if updated_sub is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook subscription not found")
    logger.info(f"Webhook {subscription_id} updated for tenant {tenant_id}")
    return updated_sub

@router.delete("/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenant_webhook(
    subscription_id: UUID,
    db: DBSession = Depends(get_db),
    current_user: UserIdentity = Depends(get_current_active_user)
):
    """Delete a webhook subscription for the current user's tenant."""
    tenant_id = current_user.tenant_id
    logger.info(f"Deleting webhook {subscription_id} for tenant {tenant_id}")
    deleted = await webhook_service.delete_subscription(db=db, tenant_id=tenant_id, subscription_id=subscription_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook subscription not found")
    logger.info(f"Webhook {subscription_id} deleted for tenant {tenant_id}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)

# Optional: Endpoint to reveal secret again? (Requires careful thought on security)
# @router.get("/{subscription_id}/secret", response_model=WebhookSubscriptionReadWithSecret)
# async def reveal_webhook_secret(...)

# Optional: Endpoint to send a test PING event?
# @router.post("/{subscription_id}/ping")
# async def ping_webhook(...) 