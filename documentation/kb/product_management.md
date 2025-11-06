# Knowledge Base: Product Management

This document provides an overview and API details for managing products within the platform. It is intended for developers integrating with the Product API.

## Introduction

Products represent the items or services offered for sale or listing via the platform API. The API provides standard RESTful CRUD (Create, Read, Update, Delete) operations and equivalent GraphQL mutations/queries for managing products and their categories.

**Tenant Context:** All product operations are automatically scoped to the tenant associated with the authenticated API key or user session. You do not need to explicitly pass a `tenant_id` in request bodies or query parameters; the system handles tenant isolation implicitly based on your authentication credentials.

## Core Concepts

*   **Product:** The central entity representing an item. Contains fields like name, description, SKU, price, stock level, activation status, and optional category association.
*   **Category:** Products can optionally belong to a category for organizational purposes. Categories are also tenant-scoped and can be hierarchical (via `parent_category_id`). (Category management details are separate).
*   **SKU (Stock Keeping Unit):** An optional, unique identifier for the product *within your tenant*. If used, it must be unique for each product within that tenant. It can be null.
*   **Tenant Scope:** All products and categories belong to a specific tenant and are only accessible via API requests authenticated for that tenant.

## Data Model

The structure of Product data is defined using Pydantic models. Refer to the source code for exact field types, validation rules, and descriptions:
*   [`src/models/product.py`](../../src/models/product.py)
    *   `ProductCreate`: Schema used in the request body for creating a new product.
    *   `ProductUpdate`: Schema used in the request body for partially updating an existing product (all fields optional).
    *   `ProductRead`: Schema representing a product returned by the API (includes `id`, `tenant_id`, `created_at`, `updated_at`).

## REST API Endpoints

General API behaviors (authentication, error handling, pagination) are covered in the main API documentation:
*   [`documentation/api/auth.md`](../api/auth.md)
*   [`documentation/api/error_handling.md`](../api/error_handling.md)
*   [`documentation/api/products.md`](../api/products.md) (May contain overlapping or more specific details)

Here is a summary focused on Product Management operations:

**(Base Path: `/api/v1`)**

### 1. Create Product

*   **Endpoint:** `POST /products`
*   **Description:** Adds a new product to your tenant's catalog.
*   **Permissions Required:** (Example) `product:create:tenant`
*   **Request Body:** `ProductCreate` schema.
    ```json
    {
      "name": "Premium Wireless Mouse",
      "description": "Ergonomic wireless mouse with long battery life.",
      "sku": "WM-PREM-BLK-01",
      "price": 49.99,
      "stock": 150,
      "category_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef", // Optional UUID
      "is_active": true
    }
    ```
*   **Success Response:** `201 Created` with the full `ProductRead` object of the newly created product in the response body. Includes a `Location` header pointing to the new resource (`/api/v1/products/{new_product_id}`).
    ```json
    {
      "id": "f0e1d2c3-b4a5-6789-0123-456789abcdef",
      "tenant_id": "YOUR_TENANT_ID",
      "name": "Premium Wireless Mouse",
      "description": "Ergonomic wireless mouse with long battery life.",
      "sku": "WM-PREM-BLK-01",
      "price": 49.99,
      "stock": 150,
      "category_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
      "is_active": true,
      "created_at": "2023-10-27T10:00:00Z",
      "updated_at": "2023-10-27T10:00:00Z"
    }
    ```
*   **Error Responses:**
    *   `400 Bad Request`: Invalid data in request body (validation error based on `ProductCreate`). See `detail` field for specifics.
    *   `401 Unauthorized`: Missing or invalid authentication credentials.
    *   `403 Forbidden`: Authenticated user lacks the required permission (`product:create:tenant`).
    *   `409 Conflict`: A product with the same SKU already exists within the tenant (if SKU is provided and uniqueness is enforced).

### 2. List Products

*   **Endpoint:** `GET /products`
*   **Description:** Retrieves a list of products belonging to your tenant. Supports filtering, sorting, and pagination.
*   **Permissions Required:** (Example) `product:read:tenant`
*   **Query Parameters:** See [`src/lib/query_parsers.py`](../../src/lib/query_parsers.py) or [`documentation/api/products.md`](../api/products.md) for details (e.g., `limit`, `offset`, `category_id`, `min_price`, `max_price`, `search_term`, `is_active`, `sort_by`, `sort_order`).
*   **Success Response:** `200 OK` with a structured response containing metadata and data.
    ```json
    {
      "metadata": {
          "offset": 0,
          "limit": 20,
          "total_count": 55, // Total matching products
          "sort_by": "created_at",
          "sort_order": "desc"
      },
      "data": [
        {
          "id": "f0e1d2c3-b4a5-6789-0123-456789abcdef",
          "tenant_id": "YOUR_TENANT_ID",
          "name": "Premium Wireless Mouse",
          // ... other ProductRead fields
          "created_at": "2023-10-27T10:00:00Z",
          "updated_at": "2023-10-27T10:00:00Z"
        }
        // ... other products (up to limit)
      ]
    }
    ```
*   **Error Responses:**
    *   `400 Bad Request`: Invalid query parameter values (e.g., non-integer limit).
    *   `401 Unauthorized`: Missing or invalid authentication credentials.
    *   `403 Forbidden`: Authenticated user lacks the required permission (`product:read:tenant`).

### 3. Get Product Details

*   **Endpoint:** `GET /products/{product_id}`
*   **Description:** Retrieves the details of a single product by its unique UUID.
*   **Permissions Required:** (Example) `product:read:tenant`
*   **Path Parameter:** `product_id` (UUID) - The ID of the product to retrieve.
*   **Success Response:** `200 OK` with the full `ProductRead` object for the specified product.
    ```json
    {
      "id": "f0e1d2c3-b4a5-6789-0123-456789abcdef",
      "tenant_id": "YOUR_TENANT_ID",
      "name": "Premium Wireless Mouse",
      // ... other ProductRead fields
      "created_at": "2023-10-27T10:00:00Z",
      "updated_at": "2023-10-27T10:00:00Z"
    }
    ```
*   **Error Responses:**
    *   `401 Unauthorized`: Missing or invalid authentication credentials.
    *   `403 Forbidden`: Authenticated user lacks the required permission (`product:read:tenant`).
    *   `404 Not Found`: No product exists with the given `product_id` within the authenticated tenant.

### 4. Update Product (Partial)

*   **Endpoint:** `PATCH /products/{product_id}`
*   **Description:** Updates one or more specific fields of an existing product. Only fields included in the request body are modified.
*   **Permissions Required:** (Example) `product:update:tenant`
*   **Path Parameter:** `product_id` (UUID) - The ID of the product to update.
*   **Request Body:** `ProductUpdate` schema (include only fields to change).
    ```json
    {
      "price": 54.99,
      "stock": 145,
      "is_active": false
    }
    ```
*   **Success Response:** `200 OK` with the full, updated `ProductRead` object.
    ```json
    {
      "id": "f0e1d2c3-b4a5-6789-0123-456789abcdef",
      "tenant_id": "YOUR_TENANT_ID",
      "name": "Premium Wireless Mouse", // Unchanged field
      "description": "Ergonomic wireless mouse with long battery life.", // Unchanged field
      "sku": "WM-PREM-BLK-01", // Unchanged field
      "price": 54.99, // Updated field
      "stock": 145, // Updated field
      "category_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef", // Unchanged field
      "is_active": false, // Updated field
      "created_at": "2023-10-27T10:00:00Z",
      "updated_at": "2023-10-27T11:30:00Z" // Updated timestamp
    }
    ```
*   **Error Responses:**
    *   `400 Bad Request`: Invalid data in request body (validation error based on `ProductUpdate`).
    *   `401 Unauthorized`: Missing or invalid authentication credentials.
    *   `403 Forbidden`: Authenticated user lacks the required permission (`product:update:tenant`).
    *   `404 Not Found`: No product exists with the given `product_id` within the authenticated tenant.
    *   `409 Conflict`: Update would result in a duplicate SKU within the tenant.

### 5. Delete Product

*   **Endpoint:** `DELETE /products/{product_id}`
*   **Description:** Deletes a product. By default, this performs a "soft delete" (marks the product as deleted or inactive but retains the record), but the exact behavior might depend on data retention policies and system configuration.
*   **Permissions Required:** (Example) `product:delete:tenant`
*   **Path Parameter:** `product_id` (UUID) - The ID of the product to delete.
*   **Success Response:** `204 No Content` on successful deletion.
*   **Error Responses:**
    *   `401 Unauthorized`: Missing or invalid authentication credentials.
    *   `403 Forbidden`: Authenticated user lacks the required permission (`product:delete:tenant`).
    *   `404 Not Found`: No product exists with the given `product_id` within the authenticated tenant.

## GraphQL API

If a GraphQL interface is enabled, it provides equivalent capabilities for managing products within the authenticated user's tenant scope.

**(Note: The following schema and examples are illustrative. Refer to the actual GraphQL schema endpoint (e.g., `/graphql`) for the definitive structure.)**

### GraphQL Types (Illustrative)

Based on `src/models/product.py`:

```graphql
type Product {
  id: ID!
  tenantId: ID! # Usually exposed as ID type
  name: String!
  description: String
  sku: String
  price: Float! # GraphQL typically uses Float for decimals
  stock: Int!
  categoryId: ID
  # category: Category # Potentially link to Category type
  isActive: Boolean!
  createdAt: String! # Often represented as ISO 8601 String
  updatedAt: String!
}

input ProductCreateInput {
  name: String!
  description: String
  sku: String
  price: Float!
  stock: Int!
  categoryId: ID
  isActive: Boolean
}

input ProductUpdateInput {
  name: String
  description: String
  sku: String
  price: Float
  stock: Int
  categoryId: ID
  isActive: Boolean
}

type ProductConnection {
  nodes: [Product!]
  totalCount: Int!
  # pageInfo: PageInfo # For cursor-based pagination
}

input ProductFilterInput {
  categoryId: ID
  minPrice: Float
  maxPrice: Float
  searchTerm: String
  isActive: Boolean
}

input ProductSortInput {
  field: String # e.g., "name", "price", "created_at"
  direction: String # e.g., "ASC", "DESC"
}
```

### 1. Create Product (Mutation)

```graphql
mutation CreateNewProduct($input: ProductCreateInput!) {
  createProduct(input: $input) {
    id
    name
    sku
    price
    stock
    isActive
    createdAt
  }
}
```
**Variables:**
```json
{
  "input": {
    "name": "GraphQL Wireless Mouse",
    "description": "A mouse created via GraphQL.",
    "sku": "GQL-WM-01",
    "price": 51.99,
    "stock": 99,
    "isActive": true
  }
}
```
**Success Response:** `200 OK` with the created product data matching the query structure.
**Errors:** Standard GraphQL errors for validation, permissions (403 equivalent), duplicates (409 equivalent).

### 2. List Products (Query)

```graphql
query ListTenantProducts($limit: Int, $offset: Int, $filter: ProductFilterInput, $sort: ProductSortInput) {
  products(limit: $limit, offset: $offset, filter: $filter, sort: $sort) {
    nodes {
      id
      name
      price
      stock
      isActive
    }
    totalCount
  }
}
```
**Variables:**
```json
{
  "limit": 10,
  "offset": 0,
  "filter": {
    "isActive": true,
    "minPrice": 50.0
  },
  "sort": {
    "field": "price",
    "direction": "ASC"
  }
}
```
**Success Response:** `200 OK` with the list structure (`ProductConnection`).
**Errors:** Standard GraphQL errors for invalid arguments or lack of read permissions.

### 3. Get Product Details (Query)

```graphql
query GetSingleProduct($productId: ID!) {
  product(id: $productId) {
    id
    name
    description
    sku
    price
    stock
    isActive
    createdAt
    updatedAt
    # category { id name } # Example of fetching related data
  }
}
```
**Variables:**
```json
{
  "productId": "f0e1d2c3-b4a5-6789-0123-456789abcdef"
}
```
**Success Response:** `200 OK` with the specific product data, or `null` if not found within the tenant.
**Errors:** Standard GraphQL errors for invalid ID format or lack of read permissions.

### 4. Update Product (Mutation)

```graphql
mutation UpdateExistingProduct($productId: ID!, $input: ProductUpdateInput!) {
  updateProduct(id: $productId, input: $input) {
    id
    name
    price # Field being updated
    stock # Field being updated
    updatedAt # Should reflect change
  }
}
```
**Variables:**
```json
{
  "productId": "f0e1d2c3-b4a5-6789-0123-456789abcdef",
  "input": {
    "price": 55.50,
    "stock": 140
  }
}
```
**Success Response:** `200 OK` with the updated product data.
**Errors:** Standard GraphQL errors for validation, permissions, not found, duplicates.

### 5. Delete Product (Mutation)

```graphql
mutation DeleteTenantProduct($productId: ID!) {
  deleteProduct(id: $productId)
}
```
**Variables:**
```json
{
  "productId": "f0e1d2c3-b4a5-6789-0123-456789abcdef"
}
```
**Success Response:** `200 OK` with `deleteProduct: true` (or similar confirmation, schema dependent).
**Errors:** Standard GraphQL errors for permissions, not found.

## Versioning & Changelog

*   API changes follow the strategy outlined in [`documentation/api/versioning.md`](../api/versioning.md).
*   Specific changes to the Product API are logged in [`documentation/changelogs/product_api.md`](../changelogs/product_api.md). 