"""
Dawn of Anarchy Knowledge Base - Model Context Protocol Server

This module implements an MCP (Model Context Protocol) server for the Dawn of Anarchy
Knowledge Base, allowing AI systems like Claude to access the knowledge base
programmatically during development through Cursor.

Based on the Model Context Protocol specification: https://modelcontextprotocol.io/
"""

import os
import sys
import json
import logging
import asyncio
import signal
import requests
from typing import Dict, List, Any, Optional, Tuple, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("mcp_server.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Knowledge Base API configuration
KB_BASE_URL = os.environ.get('ANARCHY_KB_URL', 'http://localhost:5000')
KB_API_KEY = os.environ.get('ANARCHY_KB_API_KEY', 'dev-api-key')

# MCP Protocol versions
MCP_VERSION = "0.1"
SERVER_CAPABILITIES = {
    "tools": True,  # We support tools capability
    "resources": False,  # Resources not yet implemented
    "prompts": False,  # Prompts not implemented
    "sampling": False  # Sampling not implemented
}

class MCPServer:
    """
    Model Context Protocol server implementation for the Dawn of Anarchy Knowledge Base.
    
    This server provides MCP-compatible tools for accessing the knowledge base, allowing
    AI systems to query documentation, examples, and best practices during development.
    """
    
    def __init__(self):
        """Initialize the MCP server."""
        self.tools = self._register_tools()
        self.running = False

    def _register_tools(self) -> List[Dict[str, Any]]:
        """
        Register all available tools that the MCP server provides.
        
        Returns:
            List[Dict[str, Any]]: List of tool definitions
        """
        return [
            {
                "name": "query_knowledge_base",
                "description": "Query the Dawn of Anarchy Knowledge Base for information, documentation, or best practices",
                "parameter_schema": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "The question or query to ask the knowledge base"
                        },
                        "context": {
                            "type": "string",
                            "description": "Additional context to help understand the query or narrow down the search"
                        },
                        "format": {
                            "type": "string",
                            "description": "Response format - 'text', 'json', or 'markdown'",
                            "enum": ["text", "json", "markdown"],
                            "default": "markdown"
                        }
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "search_documentation",
                "description": "Search the Dawn of Anarchy documentation for specific topics or keywords",
                "parameter_schema": {
                    "type": "object",
                    "properties": {
                        "keywords": {
                            "type": "string",
                            "description": "The keywords or terms to search for in the documentation"
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum number of results to return",
                            "default": 5
                        }
                    },
                    "required": ["keywords"]
                }
            },
            {
                "name": "get_code_example",
                "description": "Get code examples for specific Dawn of Anarchy API features or implementation patterns",
                "parameter_schema": {
                    "type": "object",
                    "properties": {
                        "feature": {
                            "type": "string",
                            "description": "The API feature or implementation pattern to get examples for"
                        },
                        "language": {
                            "type": "string",
                            "description": "Programming language for the examples (python, javascript, etc.)",
                            "default": "python"
                        }
                    },
                    "required": ["feature"]
                }
            }
        ]

    async def run_stdio(self):
        """Run the MCP server using the stdio transport."""
        logger.info("Starting Dawn of Anarchy MCP server (stdio transport)")
        self.running = True

        # Set up signal handling for graceful shutdown
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.shutdown()))

        # Main server loop
        try:
            while self.running:
                try:
                    # Read a line from stdin
                    line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
                    
                    if not line:
                        # End of stream, exit
                        break
                    
                    # Process the request
                    request = json.loads(line.strip())
                    response = await self.handle_request(request)
                    
                    # Send the response
                    response_json = json.dumps(response)
                    print(response_json, flush=True)
                    
                except json.JSONDecodeError:
                    logger.error("Received invalid JSON")
                    # Send error response
                    error_response = {
                        "error": "Invalid JSON request",
                        "status": "error"
                    }
                    print(json.dumps(error_response), flush=True)
                    
                except Exception as e:
                    logger.exception(f"Error processing request: {e}")
                    # Send error response
                    error_response = {
                        "error": f"Internal server error: {str(e)}",
                        "status": "error"
                    }
                    print(json.dumps(error_response), flush=True)
                    
        finally:
            logger.info("MCP server shutting down")

    async def shutdown(self):
        """Gracefully shutdown the server."""
        logger.info("Shutting down MCP server...")
        self.running = False

    async def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle an incoming MCP request.
        
        Args:
            request: The MCP request object
            
        Returns:
            Dict[str, Any]: The response object
        """
        request_type = request.get("type")
        
        if request_type == "info":
            # Handle info request (server information)
            return self.handle_info_request()
            
        elif request_type == "tool_call":
            # Handle tool call request
            return await self.handle_tool_call(request)
            
        else:
            # Unknown request type
            return {
                "status": "error",
                "error": f"Unsupported request type: {request_type}"
            }

    def handle_info_request(self) -> Dict[str, Any]:
        """
        Handle an info request by returning server information.
        
        Returns:
            Dict[str, Any]: Server information response
        """
        return {
            "status": "success",
            "version": MCP_VERSION,
            "capabilities": SERVER_CAPABILITIES,
            "tools": self.tools
        }

    async def handle_tool_call(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle a tool call request.
        
        Args:
            request: The tool call request
            
        Returns:
            Dict[str, Any]: The tool call response
        """
        tool_name = request.get("name")
        parameters = request.get("parameters", {})
        
        # Find the requested tool
        tool = next((t for t in self.tools if t["name"] == tool_name), None)
        
        if not tool:
            return {
                "status": "error",
                "error": f"Unknown tool: {tool_name}"
            }
        
        # Dispatch to the appropriate tool handler
        try:
            if tool_name == "query_knowledge_base":
                result = await self.tool_query_knowledge_base(parameters)
            elif tool_name == "search_documentation":
                result = await self.tool_search_documentation(parameters)
            elif tool_name == "get_code_example":
                result = await self.tool_get_code_example(parameters)
            else:
                return {
                    "status": "error",
                    "error": f"Tool handler not implemented: {tool_name}"
                }
                
            return {
                "status": "success",
                "result": result
            }
            
        except Exception as e:
            logger.exception(f"Error executing tool {tool_name}: {e}")
            return {
                "status": "error",
                "error": f"Tool execution error: {str(e)}"
            }

    async def tool_query_knowledge_base(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the query_knowledge_base tool.
        
        Args:
            parameters: Tool parameters including query, context, and format
            
        Returns:
            Dict[str, Any]: The query results
        """
        query = parameters.get("query")
        context = parameters.get("context", "")
        response_format = parameters.get("format", "markdown")
        
        if not query:
            raise ValueError("Query parameter is required")
        
        # Call the knowledge base API
        headers = {
            "Authorization": f"Bearer {KB_API_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "query": query,
            "context": context,
            "format": response_format,
            "include_search_context": True
        }
        
        async def make_request():
            return await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: requests.post(
                    f"{KB_BASE_URL}/api/mcp/query",
                    headers=headers,
                    json=payload
                )
            )
        
        response = await make_request()
        
        if response.status_code != 200:
            raise Exception(f"Knowledge base API error: {response.status_code} - {response.text}")
        
        response_data = response.json()
        
        return {
            "query": query,
            "response": response_data.get("response", "No response generated"),
            "format": response_data.get("format", response_format)
        }

    async def tool_search_documentation(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the search_documentation tool.
        
        Args:
            parameters: Tool parameters including keywords and max_results
            
        Returns:
            Dict[str, Any]: The search results
        """
        keywords = parameters.get("keywords")
        max_results = parameters.get("max_results", 5)
        
        if not keywords:
            raise ValueError("Keywords parameter is required")
        
        # Call the knowledge base search API
        async def make_request():
            return await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: requests.get(
                    f"{KB_BASE_URL}/api/search",
                    params={"q": keywords}
                )
            )
        
        response = await make_request()
        
        if response.status_code != 200:
            raise Exception(f"Search API error: {response.status_code} - {response.text}")
        
        search_results = response.json()
        
        # Limit to max_results
        limited_results = search_results[:max_results]
        
        return {
            "keywords": keywords,
            "results": limited_results,
            "total_results": len(search_results),
            "showing": len(limited_results)
        }

    async def tool_get_code_example(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the get_code_example tool.
        
        Args:
            parameters: Tool parameters including feature and language
            
        Returns:
            Dict[str, Any]: Code examples for the requested feature
        """
        feature = parameters.get("feature")
        language = parameters.get("language", "python")
        
        if not feature:
            raise ValueError("Feature parameter is required")
        
        # We'll use the query_knowledge_base tool to get code examples
        # This simulates a more specialized API that would target code examples
        query_params = {
            "query": f"Get code example for {feature}",
            "context": f"I need a {language} code example",
            "format": "markdown"
        }
        
        # Reuse the query tool
        result = await self.tool_query_knowledge_base(query_params)
        
        # Extract code blocks from markdown
        markdown_response = result.get("response", "")
        
        # Simple parser to extract code blocks (could be enhanced with a proper markdown parser)
        code_blocks = []
        lines = markdown_response.split("\n")
        in_code_block = False
        current_block = []
        current_language = ""
        
        for line in lines:
            if line.startswith("```"):
                if in_code_block:
                    # End of code block
                    in_code_block = False
                    if current_block:
                        code_blocks.append({
                            "language": current_language,
                            "code": "\n".join(current_block)
                        })
                    current_block = []
                    current_language = ""
                else:
                    # Start of code block
                    in_code_block = True
                    # Extract language if specified
                    if len(line) > 3:
                        current_language = line[3:].strip()
            elif in_code_block:
                current_block.append(line)
        
        return {
            "feature": feature,
            "language": language,
            "examples": code_blocks,
            "full_response": markdown_response
        }


async def main():
    """Run the MCP server."""
    server = MCPServer()
    await server.run_stdio()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        logger.exception(f"Unhandled exception: {e}")
        sys.exit(1) 