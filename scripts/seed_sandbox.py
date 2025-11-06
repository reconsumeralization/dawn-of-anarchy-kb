'''
Script to seed the Sandbox environment with initial test data.

Requires necessary environment variables to be set:
- SANDBOX_API_URL: Base URL of the running sandbox API.
- SANDBOX_ADMIN_API_KEY: An API key with permissions to create tenants, users etc.
'''

import os
import httpx
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

API_URL = os.getenv("SANDBOX_API_URL")
ADMIN_API_KEY = os.getenv("SANDBOX_ADMIN_API_KEY")

if not API_URL or not ADMIN_API_KEY:
    logging.error("Error: SANDBOX_API_URL and SANDBOX_ADMIN_API_KEY environment variables must be set.")
    exit(1)

# --- Data Definitions ---

TENANTS = [
    {"id": "tenant-alpha", "name": "Alpha Corp"},
    {"id": "tenant-beta", "name": "Beta Industries"},
]

USERS = {
    "tenant-alpha": [
        {"email": "alice@alpha.test", "name": "Alice Alpha"},
        {"email": "admin@alpha.test", "name": "Alpha Admin"}, # Might need role assignment
    ],
    "tenant-beta": [
        {"email": "bob@beta.test", "name": "Bob Beta"},
    ]
}

PRODUCTS = {
    "tenant-alpha": [
        {"name": "Alpha Widget", "description": "A standard widget for Alpha.", "price": 10.99},
        {"name": "Alpha Gadget", "description": "A premium gadget.", "price": 99.50},
    ],
    "tenant-beta": [
        {"name": "Beta Gizmo", "description": "Basic gizmo.", "price": 5.00},
    ]
}

# Add more data as needed (API Keys, Categories, etc.)

# --- Seeding Logic ---

def make_request(client: httpx.Client, method: str, endpoint: str, tenant_id: str = None, json_data: dict = None):
    headers = {"Authorization": f"Bearer {ADMIN_API_KEY}"}
    if tenant_id:
        headers["X-Tenant-ID"] = tenant_id # Assumes header-based tenant resolution
    
    logging.info(f"Calling {method.upper()} {endpoint} for tenant '{tenant_id or 'admin'}'...")
    try:
        response = client.request(method, endpoint, headers=headers, json=json_data, timeout=15.0)
        response.raise_for_status()
        logging.info(f" -> Success ({response.status_code})")
        return response.json()
    except httpx.HTTPStatusError as e:
        logging.error(f" -> Failed ({e.response.status_code}): {e.response.text}")
    except httpx.RequestError as e:
        logging.error(f" -> Request Failed: {e}")
    return None

def seed_tenants(client: httpx.Client):
    logging.info("--- Seeding Tenants ---")
    # Assumes an admin endpoint exists to create tenants
    # for tenant in TENANTS:
    #     make_request(client, "post", "/admin/tenants", json_data=tenant)
    logging.warning("Tenant creation endpoint not defined, skipping tenant seeding.")

def seed_users(client: httpx.Client):
    logging.info("--- Seeding Users ---")
    # Assumes a POST /users endpoint exists, scoped by tenant
    for tenant_id, user_list in USERS.items():
        for user in user_list:
            make_request(client, "post", "/users", tenant_id=tenant_id, json_data=user)

def seed_products(client: httpx.Client):
    logging.info("--- Seeding Products ---")
    # Assumes a POST /products endpoint exists, scoped by tenant
    for tenant_id, product_list in PRODUCTS.items():
        for product in product_list:
            make_request(client, "post", "/products", tenant_id=tenant_id, json_data=product)

# Add functions for other data types

def main():
    logging.info(f"Starting sandbox seeding against API: {API_URL}")
    # Use a context manager for the client
    with httpx.Client(base_url=API_URL) as client:
        seed_tenants(client)
        seed_users(client)
        seed_products(client)
        # Call other seeding functions

    logging.info("Sandbox seeding finished.")

if __name__ == "__main__":
    main() 