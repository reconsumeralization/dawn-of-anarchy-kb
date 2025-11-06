import pytest
from fastapi import FastAPI, status
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch, MagicMock, ANY
from uuid import UUID, uuid4
from datetime import datetime

# --- Target Models & Enums ---
from src.models.webhook_subscription import (
    WebhookSubscriptionRead, WebhookSubscriptionCreate, WebhookSubscriptionUpdate, 
    WebhookSubscriptionReadWithSecret, WebhookStatus
)
from src.events.types import EventType

# --- Mock User Identity ---
class MockUserIdentity:
    def __init__(self, tenant_id: UUID):
        self.tenant_id = tenant_id

# --- Mock DB Session ---
class MockDBSession: pass

# --- Test Setup ---
@pytest.fixture(scope="module")
def app() -> FastAPI:
    # Import router inside fixture to avoid top-level side effects
    from src.endpoints import webhooks
    _app = FastAPI()
    _app.include_router(webhooks.router)
    
    # Mock dependencies used directly by the router
    _app.dependency_overrides[webhooks.get_db] = lambda: MockDBSession()
    # get_current_active_user and webhook_service will be patched per test
    
    return _app

@pytest.fixture(scope="module")
def client(app: FastAPI) -> TestClient:
    return TestClient(app)

# --- Test Data ---
TENANT_ID_A = uuid4()
TENANT_ID_B = uuid4()

VALID_URL = "https://my-webhook-receiver.com/hook" 
VALID_CREATE_PAYLOAD = {
    "tenant_id": str(TENANT_ID_A), # Needs to match user for create
    "url": VALID_URL,
    "subscribed_events": [EventType.PRODUCT_CREATED.value, EventType.PRODUCT_UPDATED.value],
    "description": "Test webhook for products",
    "status": WebhookStatus.ACTIVE.value
}

VALID_UPDATE_PAYLOAD = {
    "url": "https://new-url.com/hook",
    "subscribed_events": [EventType.PRODUCT_DELETED.value],
    "status": WebhookStatus.INACTIVE.value
}

# --- Helper Function to Mock User ---
def set_mock_user(app: FastAPI, tenant_id: UUID):
    from src.endpoints import webhooks # Need router module access
    user = MockUserIdentity(tenant_id=tenant_id)
    app.dependency_overrides[webhooks.get_current_active_user] = lambda: user

def clear_mock_user(app: FastAPI):
    from src.endpoints import webhooks
    if webhooks.get_current_active_user in app.dependency_overrides:
        del app.dependency_overrides[webhooks.get_current_active_user]

# --- Test Cases ---

# Define patches commonly used
common_patches = patch('src.endpoints.webhooks.webhook_service', new_callable=AsyncMock)

@common_patches
def test_create_webhook_success(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test successful webhook creation (POST /tenant/webhooks) - 201 Created"""
    set_mock_user(app, TENANT_ID_A)
    sub_id = uuid4()
    secret = f"whsec_mock_{sub_id.hex[:6]}"
    now = datetime.now()

    # Configure mock service response
    mock_service.create_subscription.return_value = WebhookSubscriptionReadWithSecret(
        id=sub_id, 
        secret=secret, 
        created_at=now, 
        updated_at=now, 
        **VALID_CREATE_PAYLOAD
    )

    response = client.post("/tenant/webhooks/", json=VALID_CREATE_PAYLOAD)

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["id"] == str(sub_id)
    assert data["url"] == VALID_URL
    assert data["tenant_id"] == str(TENANT_ID_A)
    assert data["secret"] == secret # Secret returned on create
    assert data["subscribed_events"] == [EventType.PRODUCT_CREATED.value, EventType.PRODUCT_UPDATED.value]

    mock_service.create_subscription.assert_awaited_once()
    call_args = mock_service.create_subscription.call_args[1]
    assert call_args['tenant_id'] == TENANT_ID_A
    assert isinstance(call_args['subscription_in'], WebhookSubscriptionCreate)
    assert call_args['subscription_in'].url == VALID_URL
    
    clear_mock_user(app)

@common_patches
def test_list_webhooks_success(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test listing webhooks for a tenant (GET /tenant/webhooks) - 200 OK"""
    set_mock_user(app, TENANT_ID_A)
    sub_id_1 = uuid4()
    sub_id_2 = uuid4()
    now = datetime.now()

    mock_service.list_subscriptions.return_value = [
        WebhookSubscriptionRead(id=sub_id_1, tenant_id=TENANT_ID_A, url="https://a.com", subscribed_events=["a"], status="active", created_at=now, updated_at=now),
        WebhookSubscriptionRead(id=sub_id_2, tenant_id=TENANT_ID_A, url="https://b.com", subscribed_events=["b"], status="inactive", created_at=now, updated_at=now),
    ]

    response = client.get("/tenant/webhooks/")

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["id"] == str(sub_id_1)
    assert data[1]["id"] == str(sub_id_2)
    assert data[0]["tenant_id"] == str(TENANT_ID_A)
    assert "secret" not in data[0] # Secret should not be in list view

    mock_service.list_subscriptions.assert_awaited_once_with(db=ANY, tenant_id=TENANT_ID_A)
    clear_mock_user(app)


@common_patches
def test_get_webhook_success(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test getting a specific webhook (GET /tenant/webhooks/{id}) - 200 OK"""
    set_mock_user(app, TENANT_ID_A)
    sub_id = uuid4()
    now = datetime.now()
    
    mock_service.get_subscription.return_value = WebhookSubscriptionRead(
         id=sub_id, tenant_id=TENANT_ID_A, url=VALID_URL, subscribed_events=["a"], status="active", created_at=now, updated_at=now
    )

    response = client.get(f"/tenant/webhooks/{sub_id}")

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == str(sub_id)
    assert data["tenant_id"] == str(TENANT_ID_A)
    assert "secret" not in data

    mock_service.get_subscription.assert_awaited_once_with(db=ANY, tenant_id=TENANT_ID_A, subscription_id=sub_id)
    clear_mock_user(app)

@common_patches
def test_update_webhook_success(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test successful webhook update (PATCH /tenant/webhooks/{id}) - 200 OK"""
    set_mock_user(app, TENANT_ID_A)
    sub_id = uuid4()
    now = datetime.now()

    mock_service.update_subscription.return_value = WebhookSubscriptionRead(
        id=sub_id, 
        tenant_id=TENANT_ID_A, 
        url=VALID_UPDATE_PAYLOAD["url"], # Reflects update 
        subscribed_events=VALID_UPDATE_PAYLOAD["subscribed_events"],
        status=VALID_UPDATE_PAYLOAD["status"],
        created_at=now, 
        updated_at=datetime.now() # Should be later
    )

    response = client.patch(f"/tenant/webhooks/{sub_id}", json=VALID_UPDATE_PAYLOAD)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == str(sub_id)
    assert data["url"] == VALID_UPDATE_PAYLOAD["url"]
    assert data["status"] == WebhookStatus.INACTIVE.value
    assert data["subscribed_events"] == [EventType.PRODUCT_DELETED.value]
    assert "secret" not in data

    mock_service.update_subscription.assert_awaited_once()
    call_args = mock_service.update_subscription.call_args[1]
    assert call_args['tenant_id'] == TENANT_ID_A
    assert call_args['subscription_id'] == sub_id
    assert isinstance(call_args['subscription_in'], WebhookSubscriptionUpdate)
    assert call_args['subscription_in'].url == VALID_UPDATE_PAYLOAD["url"]
    
    clear_mock_user(app)

@common_patches
def test_delete_webhook_success(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test successful webhook deletion (DELETE /tenant/webhooks/{id}) - 204 No Content"""
    set_mock_user(app, TENANT_ID_A)
    sub_id = uuid4()
    mock_service.delete_subscription.return_value = True # Simulate successful delete

    response = client.delete(f"/tenant/webhooks/{sub_id}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    mock_service.delete_subscription.assert_awaited_once_with(db=ANY, tenant_id=TENANT_ID_A, subscription_id=sub_id)
    clear_mock_user(app)

# --- Validation Tests ---

@common_patches
def test_create_webhook_invalid_url(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test create webhook with invalid URL - 422 Unprocessable Entity"""
    set_mock_user(app, TENANT_ID_A)
    payload = VALID_CREATE_PAYLOAD.copy()
    payload["url"] = "not-a-valid-url"

    response = client.post("/tenant/webhooks/", json=payload)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    clear_mock_user(app)

@common_patches
def test_create_webhook_invalid_event(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test create webhook with invalid event type - 422 Unprocessable Entity"""
    set_mock_user(app, TENANT_ID_A)
    payload = VALID_CREATE_PAYLOAD.copy()
    payload["subscribed_events"] = ["product.created", "invalid.event"]

    response = client.post("/tenant/webhooks/", json=payload)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    clear_mock_user(app)

# --- Not Found Tests ---

@common_patches
def test_get_webhook_not_found(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test GET non-existent webhook - 404 Not Found"""
    set_mock_user(app, TENANT_ID_A)
    sub_id = uuid4()
    mock_service.get_subscription.return_value = None

    response = client.get(f"/tenant/webhooks/{sub_id}")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    mock_service.get_subscription.assert_awaited_once_with(db=ANY, tenant_id=TENANT_ID_A, subscription_id=sub_id)
    clear_mock_user(app)

@common_patches
def test_update_webhook_not_found(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test PATCH non-existent webhook - 404 Not Found"""
    set_mock_user(app, TENANT_ID_A)
    sub_id = uuid4()
    mock_service.update_subscription.return_value = None

    response = client.patch(f"/tenant/webhooks/{sub_id}", json=VALID_UPDATE_PAYLOAD)
    assert response.status_code == status.HTTP_404_NOT_FOUND
    mock_service.update_subscription.assert_awaited_once()
    clear_mock_user(app)

@common_patches
def test_delete_webhook_not_found(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test DELETE non-existent webhook - 404 Not Found"""
    set_mock_user(app, TENANT_ID_A)
    sub_id = uuid4()
    mock_service.delete_subscription.return_value = False

    response = client.delete(f"/tenant/webhooks/{sub_id}")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    mock_service.delete_subscription.assert_awaited_once_with(db=ANY, tenant_id=TENANT_ID_A, subscription_id=sub_id)
    clear_mock_user(app)

# --- Auth & Tenant Isolation Tests ---

# Patch get_current_active_user specifically for this test
@patch('src.endpoints.webhooks.get_current_active_user')
def test_webhook_endpoint_unauthenticated(mock_get_user: MagicMock, client: TestClient, app: FastAPI):
    """Test accessing webhook endpoints without authentication - 401/403"""
    from fastapi import HTTPException # Need HTTPException for mock
    mock_get_user.side_effect = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    
    # Re-apply override for this specific test context
    original_override = app.dependency_overrides.get(webhooks.get_current_active_user)
    app.dependency_overrides[webhooks.get_current_active_user] = mock_get_user

    response_get = client.get("/tenant/webhooks/")
    assert response_get.status_code == status.HTTP_401_UNAUTHORIZED

    response_post = client.post("/tenant/webhooks/", json=VALID_CREATE_PAYLOAD) # Payload doesn't matter here
    assert response_post.status_code == status.HTTP_401_UNAUTHORIZED
    
    # Clean up override
    if original_override:
         app.dependency_overrides[webhooks.get_current_active_user] = original_override
    else:
         del app.dependency_overrides[webhooks.get_current_active_user]

@common_patches
def test_create_webhook_mismatched_tenant_id(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test creating webhook where payload tenant_id mismatches user's tenant - 403 Forbidden"""
    set_mock_user(app, TENANT_ID_A) # User belongs to Tenant A
    payload = VALID_CREATE_PAYLOAD.copy()
    payload["tenant_id"] = str(TENANT_ID_B) # Payload specifies Tenant B

    response = client.post("/tenant/webhooks/", json=payload)
    
    # Endpoint logic should catch this mismatch before calling service
    assert response.status_code == status.HTTP_403_FORBIDDEN 
    mock_service.create_subscription.assert_not_awaited() # Service should not be called
    clear_mock_user(app)


@common_patches
def test_get_webhook_wrong_tenant(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test User A cannot GET webhook belonging to Tenant B - 404 Not Found"""
    set_mock_user(app, TENANT_ID_A) # User is Tenant A
    webhook_id_tenant_b = uuid4() # ID belongs to Tenant B conceptually
    
    # Mock service to return None when Tenant A asks for Tenant B's webhook
    mock_service.get_subscription.return_value = None 
    
    response = client.get(f"/tenant/webhooks/{webhook_id_tenant_b}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    # Verify service was called with User A's tenant ID
    mock_service.get_subscription.assert_awaited_once_with(db=ANY, tenant_id=TENANT_ID_A, subscription_id=webhook_id_tenant_b)
    clear_mock_user(app)

@common_patches
def test_update_webhook_wrong_tenant(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test User A cannot PATCH webhook belonging to Tenant B - 404 Not Found"""
    set_mock_user(app, TENANT_ID_A)
    webhook_id_tenant_b = uuid4()
    
    # Mock service update to return None (as if not found for Tenant A)
    mock_service.update_subscription.return_value = None

    response = client.patch(f"/tenant/webhooks/{webhook_id_tenant_b}", json=VALID_UPDATE_PAYLOAD)
    
    assert response.status_code == status.HTTP_404_NOT_FOUND
    mock_service.update_subscription.assert_awaited_once()
    call_args = mock_service.update_subscription.call_args[1]
    assert call_args['tenant_id'] == TENANT_ID_A # Check it was called with User A's tenant
    assert call_args['subscription_id'] == webhook_id_tenant_b
    clear_mock_user(app)

@common_patches
def test_delete_webhook_wrong_tenant(mock_service: AsyncMock, client: TestClient, app: FastAPI):
    """Test User A cannot DELETE webhook belonging to Tenant B - 404 Not Found"""
    set_mock_user(app, TENANT_ID_A)
    webhook_id_tenant_b = uuid4()
    
    # Mock service delete to return False (as if not found for Tenant A)
    mock_service.delete_subscription.return_value = False

    response = client.delete(f"/tenant/webhooks/{webhook_id_tenant_b}")
    
    assert response.status_code == status.HTTP_404_NOT_FOUND
    mock_service.delete_subscription.assert_awaited_once_with(db=ANY, tenant_id=TENANT_ID_A, subscription_id=webhook_id_tenant_b)
    clear_mock_user(app) 