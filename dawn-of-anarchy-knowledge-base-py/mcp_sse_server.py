"""
Dawn of Anarchy Knowledge Base - Model Context Protocol SSE Server

This module implements an MCP (Model Context Protocol) server with SSE transport
for the Dawn of Anarchy Knowledge Base, allowing AI systems like Claude to
access the knowledge base through Cursor across network boundaries.

Based on the Model Context Protocol specification: https://modelcontextprotocol.io/
"""

import os
import json
import logging
import asyncio
import signal
import sys
import uuid
from typing import Dict, Any, List, Optional

import aiohttp
from aiohttp import web
import requests

# Import the core MCP server implementation for shared functionality
from mcp_server import MCPServer, KB_BASE_URL, KB_API_KEY

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("mcp_sse_server.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Default host and port for the SSE server
DEFAULT_HOST = os.environ.get('MCP_SSE_HOST', '127.0.0.1')
DEFAULT_PORT = int(os.environ.get('MCP_SSE_PORT', 8765))

class MCPSSEServer(MCPServer):
    """
    Model Context Protocol server implementation using SSE transport.
    
    This extends the base MCP server to add SSE (Server-Sent Events) capability,
    allowing the server to be accessed over the network.
    """
    
    def __init__(self):
        """Initialize the SSE-based MCP server."""
        super().__init__()
        self.app = web.Application()
        self.setup_routes()
        self.active_connections = {}
        
    def setup_routes(self):
        """Set up the web routes for the SSE server."""
        self.app.router.add_get("/", self.handle_root)
        self.app.router.add_get("/info", self.handle_info)
        self.app.router.add_get("/events", self.handle_events)
        self.app.router.add_post("/tool-call", self.handle_tool_call_http)
        
    async def handle_root(self, request):
        """
        Handle requests to the root path with basic server information.
        
        Args:
            request: The HTTP request
            
        Returns:
            web.Response: Basic information about the server
        """
        return web.json_response({
            "name": "Dawn of Anarchy Knowledge Base MCP Server",
            "description": "MCP server providing access to the Dawn of Anarchy Knowledge Base",
            "version": "1.0.0",
            "transport": "SSE",
            "endpoints": {
                "info": "/info",
                "events": "/events",
                "tool_call": "/tool-call"
            }
        })
        
    async def handle_info(self, request):
        """
        Handle requests for server information.
        
        Args:
            request: The HTTP request
            
        Returns:
            web.Response: Server information including capabilities and tools
        """
        info_response = self.handle_info_request()
        return web.json_response(info_response)
        
    async def handle_events(self, request):
        """
        Handle SSE event stream requests.
        
        This establishes a persistent connection for server-sent events.
        
        Args:
            request: The HTTP request
            
        Returns:
            web.StreamResponse: SSE event stream
        """
        # Create a unique ID for this client connection
        client_id = str(uuid.uuid4())
        
        # Set up the SSE response
        response = web.StreamResponse()
        response.headers['Content-Type'] = 'text/event-stream'
        response.headers['Cache-Control'] = 'no-cache'
        response.headers['Connection'] = 'keep-alive'
        response.headers['Access-Control-Allow-Origin'] = '*'
        
        await response.prepare(request)
        
        # Store the response for sending events later
        self.active_connections[client_id] = response
        
        # Send initial connection established event
        event_data = {
            "type": "connection_established",
            "client_id": client_id
        }
        await self.send_sse_event(client_id, "connection", json.dumps(event_data))
        
        # Keep the connection open until the client disconnects
        try:
            while True:
                await asyncio.sleep(60)  # Heartbeat to keep connection alive
                await self.send_sse_event(client_id, "heartbeat", json.dumps({"timestamp": asyncio.get_event_loop().time()}))
        except ConnectionResetError:
            logger.info(f"Client {client_id} disconnected")
        finally:
            # Clean up the connection when the client disconnects
            if client_id in self.active_connections:
                del self.active_connections[client_id]
                
        return response
        
    async def handle_tool_call_http(self, request):
        """
        Handle tool call requests via HTTP POST.
        
        Args:
            request: The HTTP request containing the tool call
            
        Returns:
            web.Response: Tool call response
        """
        try:
            # Parse the request body
            body = await request.json()
            
            # Validate the request
            if not all(k in body for k in ["name", "parameters"]):
                return web.json_response({
                    "status": "error",
                    "error": "Invalid request format. Required fields: name, parameters"
                }, status=400)
                
            # Process the tool call
            tool_call_request = {
                "type": "tool_call",
                "name": body["name"],
                "parameters": body["parameters"]
            }
            
            # Handle the tool call using the shared handler
            response = await self.handle_tool_call(tool_call_request)
            
            # Return the response
            return web.json_response(response)
            
        except json.JSONDecodeError:
            return web.json_response({
                "status": "error",
                "error": "Invalid JSON in request body"
            }, status=400)
            
        except Exception as e:
            logger.exception(f"Error handling tool call: {e}")
            return web.json_response({
                "status": "error",
                "error": f"Internal server error: {str(e)}"
            }, status=500)
            
    async def send_sse_event(self, client_id: str, event_type: str, data: str):
        """
        Send an SSE event to a specific client.
        
        Args:
            client_id: The client's unique ID
            event_type: The type of event
            data: The event data (JSON string)
        """
        if client_id not in self.active_connections:
            logger.warning(f"Attempted to send event to unknown client: {client_id}")
            return
            
        response = self.active_connections[client_id]
        
        try:
            await response.write(f"event: {event_type}\n".encode('utf-8'))
            await response.write(f"data: {data}\n\n".encode('utf-8'))
            await response.drain()
        except ConnectionResetError:
            logger.info(f"Client {client_id} disconnected while sending event")
            if client_id in self.active_connections:
                del self.active_connections[client_id]
                
    async def run_sse(self, host=DEFAULT_HOST, port=DEFAULT_PORT):
        """
        Run the MCP server using SSE transport.
        
        Args:
            host: Host to bind the server to
            port: Port to listen on
        """
        logger.info(f"Starting Dawn of Anarchy MCP server (SSE transport) on {host}:{port}")
        
        # Set up signal handling for graceful shutdown
        for sig in (signal.SIGINT, signal.SIGTERM):
            asyncio.get_event_loop().add_signal_handler(
                sig, lambda: asyncio.create_task(self.shutdown_sse())
            )
            
        # Start the web server
        runner = web.AppRunner(self.app)
        await runner.setup()
        site = web.TCPSite(runner, host, port)
        await site.start()
        
        logger.info(f"MCP SSE server running at http://{host}:{port}")
        
        # Keep the server running
        while True:
            await asyncio.sleep(3600)  # Run indefinitely
            
    async def shutdown_sse(self):
        """Gracefully shut down the SSE server."""
        logger.info("Shutting down MCP SSE server...")
        
        # Close all active client connections
        for client_id, response in list(self.active_connections.items()):
            try:
                await self.send_sse_event(client_id, "shutdown", json.dumps({"message": "Server shutting down"}))
            except:
                pass  # Ignore errors during shutdown
                
        self.active_connections.clear()
        
        # Stop the application
        for task in asyncio.all_tasks():
            if task is not asyncio.current_task():
                task.cancel()
                
        asyncio.get_event_loop().stop()


async def main():
    """Run the MCP SSE server."""
    # Get host and port from environment or command line
    import sys
    
    host = DEFAULT_HOST
    port = DEFAULT_PORT
    
    if len(sys.argv) > 1:
        host_port = sys.argv[1].split(':')
        if len(host_port) == 2:
            host, port_str = host_port
            try:
                port = int(port_str)
            except ValueError:
                logger.error(f"Invalid port: {port_str}")
                sys.exit(1)
        else:
            # Assume it's just the port
            try:
                port = int(sys.argv[1])
            except ValueError:
                host = sys.argv[1]
    
    server = MCPSSEServer()
    await server.run_sse(host, port)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        logger.exception(f"Unhandled exception: {e}")
        sys.exit(1) 