"""
AI Development Demonstration with Dawn of Anarchy MCP

This script demonstrates how an AI system can leverage the Dawn of Anarchy
Knowledge Base during development through the MCP API.

It simulates an AI-assisted development workflow where the AI queries the
knowledge base for information needed to complete programming tasks.
"""

import os
import sys
import json
import logging
from mcp_client import create_client, MCPClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Sample development tasks that require knowledge base access
DEVELOPMENT_TASKS = [
    {
        "task": "Create a GraphQL query to fetch product variants",
        "context": "Building an inventory management app that needs to display product variants"
    },
    {
        "task": "Implement webhook validation for a custom app",
        "context": "Need to verify that incoming webhook requests are authentic"
    },
    {
        "task": "Write code to update product metafields via the Admin API",
        "context": "Custom app that stores additional product data in metafields"
    }
]

def ai_development_assistant(client: MCPClient, task: str, context: str) -> None:
    """
    Simulate an AI development assistant using the knowledge base to help with tasks.
    
    Args:
        client: The MCP client to use for knowledge base access
        task: The development task to complete
        context: Additional context about the task
    """
    print("\n" + "="*80)
    print(f"DEVELOPMENT TASK: {task}")
    print(f"CONTEXT: {context}")
    print("="*80 + "\n")
    
    print("AI: I'll help with this task. Let me check the Dawn of Anarchy Knowledge Base...")
    
    # First, query the knowledge base to get information about the task
    query = f"How do I {task.lower()}?"
    
    try:
        # Get detailed information in markdown format
        print("\nQuerying knowledge base for guidance...")
        response = client.get_markdown_response(query, context)
        
        print("\n----- KNOWLEDGE BASE RESPONSE -----")
        print(response)
        print("----- END RESPONSE -----\n")
        
        # Simulate AI using this information to generate code
        print("AI: Based on the knowledge base information, here's how I would implement this:")
        
        # Generate simulated code based on the task
        if "GraphQL query" in task:
            generate_graphql_sample(task)
        elif "webhook validation" in task:
            generate_webhook_sample(task)
        elif "metafields" in task:
            generate_metafields_sample(task)
        else:
            print("AI: I'm not sure how to generate code for this specific task.")
        
        # Ask follow-up question to the knowledge base (deeper technical details)
        follow_up = f"What are the best practices for {task.lower()}?"
        print("\nAI: Let me check for best practices...")
        
        best_practices = client.get_text_response(follow_up, context)
        
        print("\n----- BEST PRACTICES -----")
        print(best_practices)
        print("----- END BEST PRACTICES -----\n")
        
        print("AI: I've incorporated these best practices into the implementation.")
        
    except Exception as e:
        logger.error(f"Error accessing knowledge base: {e}")
        print(f"AI: I encountered an error accessing the knowledge base: {e}")


def generate_graphql_sample(task: str) -> None:
    """Generate a sample GraphQL query based on the task description."""
    print("\n```graphql")
    print("query GetProductVariants($productId: ID!, $first: Int!) {")
    print("  product(id: $productId) {")
    print("    id")
    print("    title")
    print("    variants(first: $first) {")
    print("      edges {")
    print("        node {")
    print("          id")
    print("          title")
    print("          sku")
    print("          price")
    print("          inventoryQuantity")
    print("          selectedOptions {")
    print("            name")
    print("            value")
    print("          }")
    print("        }")
    print("      }")
    print("    }")
    print("  }")
    print("}")
    print("```\n")
    
    print("// JavaScript implementation using the query:")
    print("```javascript")
    print("async function fetchProductVariants(productId) {")
    print("  const response = await fetch('/admin/api/graphql.json', {")
    print("    method: 'POST',")
    print("    headers: {")
    print("      'Content-Type': 'application/json',")
    print("      'X-Shopify-Access-Token': accessToken")
    print("    },")
    print("    body: JSON.stringify({")
    print("      query: GET_PRODUCT_VARIANTS_QUERY,")
    print("      variables: {")
    print("        productId: `gid://shopify/Product/${productId}`,")
    print("        first: 50")
    print("      }")
    print("    })")
    print("  });")
    print("  ")
    print("  const result = await response.json();")
    print("  return result.data.product.variants.edges.map(edge => edge.node);")
    print("}")
    print("```")


def generate_webhook_sample(task: str) -> None:
    """Generate a sample webhook validation implementation."""
    print("\n```python")
    print("import hmac")
    print("import hashlib")
    print("import base64")
    print("from flask import request, abort")
    print("")
    print("def verify_webhook(data, hmac_header, secret):")
    print("    \"\"\"")
    print("    Verify that a webhook request is authentic.")
    print("    ")
    print("    Args:")
    print("        data: The request body as bytes")
    print("        hmac_header: The X-Shopify-Hmac-SHA256 header value")
    print("        secret: The webhook secret")
    print("    ")
    print("    Returns:")
    print("        bool: True if the webhook is authentic, False otherwise")
    print("    \"\"\"")
    print("    digest = hmac.new(secret.encode('utf-8'), data, hashlib.sha256).digest()")
    print("    computed_hmac = base64.b64encode(digest).decode('utf-8')")
    print("    return hmac.compare_digest(computed_hmac, hmac_header)")
    print("")
    print("@app.route('/webhooks/orders', methods=['POST'])")
    print("def order_webhook():")
    print("    # Get the HMAC header")
    print("    hmac_header = request.headers.get('X-Shopify-Hmac-SHA256')")
    print("    if not hmac_header:")
    print("        abort(403, 'HMAC validation failed: header missing')")
    print("    ")
    print("    # Get the request body as bytes")
    print("    data = request.get_data()")
    print("    if not data:")
    print("        abort(400, 'Request body empty')")
    print("    ")
    print("    # Verify the webhook")
    print("    webhook_secret = os.environ.get('WEBHOOK_SECRET')")
    print("    if not verify_webhook(data, hmac_header, webhook_secret):")
    print("        abort(403, 'HMAC validation failed')")
    print("    ")
    print("    # Process the webhook")
    print("    webhook_data = request.json")
    print("    order_id = webhook_data.get('id')")
    print("    print(f'Processing order {order_id}')")
    print("    ")
    print("    # Process the order...")
    print("    ")
    print("    return 'Webhook processed', 200")
    print("```")


def generate_metafields_sample(task: str) -> None:
    """Generate a sample metafields implementation."""
    print("\n```python")
    print("import requests")
    print("import json")
    print("")
    print("def update_product_metafield(product_id, namespace, key, value, value_type, access_token, shop_url):")
    print("    \"\"\"")
    print("    Update a product metafield via the Admin GraphQL API.")
    print("    ")
    print("    Args:")
    print("        product_id: The product ID (without the gid prefix)")
    print("        namespace: The metafield namespace")
    print("        key: The metafield key")
    print("        value: The metafield value")
    print("        value_type: The metafield value type (e.g., 'string', 'integer', 'json_string')")
    print("        access_token: The access token for API authentication")
    print("        shop_url: The shop URL (e.g., 'my-shop.myshopify.com')")
    print("    ")
    print("    Returns:")
    print("        dict: The response data containing the updated metafield")
    print("    \"\"\"")
    print("    # Convert product ID to global ID format if needed")
    print("    if not product_id.startswith('gid://'):")
    print("        product_id = f'gid://shopify/Product/{product_id}'")
    print("    ")
    print("    # Format the metafield value based on type")
    print("    if value_type == 'json_string':")
    print("        value = json.dumps(value)")
    print("    ")
    print("    # Construct the GraphQL mutation")
    print("    mutation = '''")
    print("    mutation productMetafieldSet($input: ProductMetafieldSetInput!) {")
    print("      productMetafieldSet(input: $input) {")
    print("        metafield {")
    print("          id")
    print("          namespace")
    print("          key")
    print("          value")
    print("          createdAt")
    print("          updatedAt")
    print("        }")
    print("        userErrors {")
    print("          field")
    print("          message")
    print("        }")
    print("      }")
    print("    }")
    print("    '''")
    print("    ")
    print("    # Set up the request variables")
    print("    variables = {")
    print("        'input': {")
    print("            'productId': product_id,")
    print("            'namespace': namespace,")
    print("            'key': key,")
    print("            'value': value,")
    print("            'type': value_type.upper()")
    print("        }")
    print("    }")
    print("    ")
    print("    # Make the API request")
    print("    url = f'https://{shop_url}/admin/api/2023-10/graphql.json'")
    print("    headers = {")
    print("        'Content-Type': 'application/json',")
    print("        'X-Shopify-Access-Token': access_token")
    print("    }")
    print("    response = requests.post(")
    print("        url, ")
    print("        headers=headers,")
    print("        json={'query': mutation, 'variables': variables}")
    print("    )")
    print("    response.raise_for_status()")
    print("    ")
    print("    # Parse and return the response")
    print("    data = response.json()")
    print("    if 'errors' in data:")
    print("        raise Exception(f\"GraphQL errors: {data['errors']}\")")
    print("    ")
    print("    return data['data']['productMetafieldSet']")
    print("```")
    
    print("\nExample usage:")
    print("```python")
    print("# Update a product's inventory metadata")
    print("result = update_product_metafield(")
    print("    product_id='123456789',")
    print("    namespace='inventory',")
    print("    key='restock_date',")
    print("    value='2023-12-15',")
    print("    value_type='string',")
    print("    access_token='shpat_1234567890abcdef',")
    print("    shop_url='my-store.myshopify.com'")
    print(")")
    print("print(f\"Updated metafield: {result['metafield']['id']}\")")
    print("```")


def main():
    """Run the AI development assistant demonstration."""
    print("Dawn of Anarchy AI Development Assistant Demonstration")
    print("-----------------------------------------------------")
    print("This demo shows how an AI system can use the MCP API to access")
    print("the knowledge base during development tasks.\n")
    
    # First try to use environment variables
    base_url = os.environ.get('ANARCHY_KB_URL')
    api_key = os.environ.get('ANARCHY_MCP_API_KEY')
    
    # If not set, use command line arguments or defaults
    if len(sys.argv) > 1:
        base_url = sys.argv[1]
    else:
        base_url = base_url or "http://localhost:5000"
        
    if len(sys.argv) > 2:
        api_key = sys.argv[2]
    else:
        api_key = api_key or "dev-api-key"
    
    print(f"Using knowledge base at: {base_url}")
    
    try:
        # Create MCP client
        client = MCPClient(base_url, api_key)
        
        # Run through the sample development tasks
        for task_info in DEVELOPMENT_TASKS:
            ai_development_assistant(client, task_info["task"], task_info["context"])
            
            # Ask if the user wants to continue to the next task
            if task_info != DEVELOPMENT_TASKS[-1]:
                input("\nPress Enter to continue to the next task...")
        
        print("\nDemonstration complete! This shows how AI can use the Dawn of Anarchy")
        print("Knowledge Base to assist with development tasks.")
        
    except Exception as e:
        logger.error(f"Error in AI development demonstration: {e}")
        print(f"\nERROR: {e}")
        print("\nTo run this demo, make sure:")
        print("1. The Dawn of Anarchy Knowledge Base is running")
        print("2. You've set the correct URL and API key")
        print("\nUsage: python ai_dev_demo.py [base_url] [api_key]")
        sys.exit(1)


if __name__ == "__main__":
    main() 