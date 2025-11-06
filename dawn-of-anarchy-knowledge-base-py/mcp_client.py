"""
Dawn of Anarchy MCP Client

This module provides a Python client for interacting with the Dawn of Anarchy 
Knowledge Base MCP API, allowing AI systems to programmatically query the 
knowledge base during development.
"""

import os
import requests
import json
import logging
from typing import Optional, Dict, Any, Union

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MCPClient:
    """
    Client for the Dawn of Anarchy Knowledge Base MCP API.
    
    This client provides methods to query the knowledge base programmatically,
    allowing AI systems to access documentation, examples, and best practices
    during development.
    """
    
    def __init__(self, base_url: str, api_key: str):
        """
        Initialize the MCP client.
        
        Args:
            base_url (str): The base URL of the Dawn of Anarchy Knowledge Base
            api_key (str): The API key for authenticating with the MCP API
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
    
    def query(self, 
              query_text: str, 
              context: Optional[str] = None, 
              response_format: str = "text",
              include_search_context: bool = True) -> Dict[str, Any]:
        """
        Query the Dawn of Anarchy Knowledge Base.
        
        Args:
            query_text (str): The question or search query for the knowledge base
            context (str, optional): Additional context to help understand the query
            response_format (str, optional): Response format - 'text', 'json', or 'markdown'
            include_search_context (bool, optional): Whether to automatically search for
                                                    relevant content in the knowledge base
        
        Returns:
            Dict[str, Any]: The response from the API containing the answer to the query
        
        Raises:
            requests.exceptions.RequestException: If the API request fails
            ValueError: If the response contains an error
        """
        url = f"{self.base_url}/api/mcp/query"
        
        payload = {
            "query": query_text,
            "format": response_format,
            "include_search_context": include_search_context
        }
        
        if context:
            payload["context"] = context
        
        try:
            response = requests.post(url, headers=self.headers, json=payload)
            response.raise_for_status()  # Raise exception for non-2xx responses
            
            result = response.json()
            
            if "error" in result:
                raise ValueError(f"API Error: {result['error']}")
                
            return result
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Error querying knowledge base: {e}")
            raise
    
    def get_text_response(self, 
                         query_text: str, 
                         context: Optional[str] = None) -> str:
        """
        Get a plain text response from the knowledge base.
        
        Args:
            query_text (str): The question or search query
            context (str, optional): Additional context for the query
        
        Returns:
            str: The text response from the knowledge base
        """
        result = self.query(query_text, context, response_format="text")
        return result["response"]
    
    def get_markdown_response(self, 
                             query_text: str, 
                             context: Optional[str] = None) -> str:
        """
        Get a markdown-formatted response from the knowledge base.
        
        Args:
            query_text (str): The question or search query
            context (str, optional): Additional context for the query
        
        Returns:
            str: The markdown-formatted response
        """
        result = self.query(query_text, context, response_format="markdown")
        return result["response"]
    
    def get_json_response(self, 
                         query_text: str, 
                         context: Optional[str] = None) -> Union[Dict[str, Any], str]:
        """
        Get a JSON-formatted response from the knowledge base.
        
        Args:
            query_text (str): The question or search query
            context (str, optional): Additional context for the query
        
        Returns:
            Union[Dict[str, Any], str]: The JSON response, either parsed as a dict
                                      or as a string if parsing fails
        """
        result = self.query(query_text, context, response_format="json")
        return result["response"]


def create_client(base_url: Optional[str] = None, api_key: Optional[str] = None) -> MCPClient:
    """
    Create a client instance with environment variables or provided values.
    
    Args:
        base_url (str, optional): The base URL of the knowledge base
        api_key (str, optional): The API key for authentication
    
    Returns:
        MCPClient: An initialized client instance
        
    Raises:
        ValueError: If required values are not provided or found in environment
    """
    # Get values from environment if not provided
    base_url = base_url or os.environ.get('ANARCHY_KB_URL')
    api_key = api_key or os.environ.get('ANARCHY_MCP_API_KEY')
    
    # Validate required values
    if not base_url:
        raise ValueError("Base URL must be provided or set in ANARCHY_KB_URL environment variable")
    if not api_key:
        raise ValueError("API key must be provided or set in ANARCHY_MCP_API_KEY environment variable")
    
    return MCPClient(base_url, api_key)


# Example usage
if __name__ == "__main__":
    # Create client with values from environment variables
    try:
        client = create_client()
        
        # Example query
        response = client.get_markdown_response(
            "How do I implement product metafields?",
            context="I'm building an inventory management app"
        )
        
        print(response)
        
    except Exception as e:
        logger.error(f"Error in example: {e}")
        print(f"Error: {e}")
        print("\nTo use this example, set the following environment variables:")
        print("  ANARCHY_KB_URL - The URL of the knowledge base (e.g., http://localhost:5000)")
        print("  ANARCHY_MCP_API_KEY - Your API key for the MCP API") 