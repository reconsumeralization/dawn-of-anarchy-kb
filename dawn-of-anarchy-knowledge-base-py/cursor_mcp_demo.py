#!/usr/bin/env python
"""
Dawn of Anarchy Knowledge Base - Cursor MCP Integration Demo

This script demonstrates how to set up and use the Dawn of Anarchy Knowledge Base
through the Model Context Protocol (MCP) in Cursor.

It shows:
1. How to configure Cursor for MCP integration
2. How to start MCP servers
3. Example queries and interactions
"""

import os
import sys
import json
import subprocess
import time
import webbrowser
import signal
import pathlib
from typing import Dict, Any, Optional, List

# Configure colored output
try:
    from colorama import init, Fore, Style
    init()
    
    def print_header(text):
        print(f"{Fore.CYAN}{Style.BRIGHT}{text}{Style.RESET_ALL}")
        
    def print_success(text):
        print(f"{Fore.GREEN}{text}{Style.RESET_ALL}")
        
    def print_error(text):
        print(f"{Fore.RED}{text}{Style.RESET_ALL}")
        
    def print_code(text):
        print(f"{Fore.YELLOW}{text}{Style.RESET_ALL}")
        
    def print_command(text):
        print(f"{Fore.MAGENTA}$ {text}{Style.RESET_ALL}")
except ImportError:
    def print_header(text):
        print(f"\n=== {text} ===")
        
    def print_success(text):
        print(f"SUCCESS: {text}")
        
    def print_error(text):
        print(f"ERROR: {text}")
        
    def print_code(text):
        print(f"\n{text}\n")
        
    def print_command(text):
        print(f"$ {text}")

# Get the repository root directory
REPO_ROOT = pathlib.Path(__file__).parent

def check_prerequisites():
    """Check if all prerequisites are installed."""
    print_header("Checking Prerequisites")
    
    # Check Python version
    python_version = sys.version_info
    if python_version.major < 3 or (python_version.major == 3 and python_version.minor < 8):
        print_error("Python 3.8+ is required")
        return False
    print_success(f"Python {python_version.major}.{python_version.minor}.{python_version.micro} is installed")
    
    # Check if required packages are installed
    try:
        import flask
        print_success("Flask is installed")
    except ImportError:
        print_error("Flask is not installed. Run: pip install -r requirements.txt")
        return False
        
    try:
        import aiohttp
        print_success("aiohttp is installed")
    except ImportError:
        print_error("aiohttp is not installed. Run: pip install -r requirements.txt")
        return False
    
    # Check if the knowledge base server has content files
    data_dir = REPO_ROOT / "data"
    if not data_dir.exists() or not list(data_dir.glob("*.json")):
        print_error("No content files found in the data directory")
        return False
    print_success(f"Found {len(list(data_dir.glob('*.json')))} content files")
    
    return True

def generate_cursor_settings():
    """Generate sample Cursor settings for MCP integration."""
    print_header("Cursor MCP Configuration")
    
    stdio_config = {
        "mcp": {
            "servers": [
                {
                    "name": "Dawn of Anarchy Knowledge Base",
                    "description": "Access Dawn of Anarchy documentation and code examples",
                    "command": [
                        "python", "-m", "dawn-of-anarchy-knowledge-base-py.mcp_server"
                    ],
                    "transport": "stdio"
                }
            ]
        }
    }
    
    sse_config = {
        "mcp": {
            "servers": [
                {
                    "name": "Dawn of Anarchy Knowledge Base",
                    "description": "Access Dawn of Anarchy documentation and code examples",
                    "transport": "sse",
                    "url": "http://localhost:8765"
                }
            ]
        }
    }
    
    print("To use the Dawn of Anarchy Knowledge Base in Cursor, you need to add MCP configuration to your Cursor settings.")
    print("\nFor stdio transport (local only):")
    print_code(json.dumps(stdio_config, indent=2))
    
    print("\nFor SSE transport (can be shared across network):")
    print_code(json.dumps(sse_config, indent=2))
    
    # Create a settings file in the current directory
    settings_file = REPO_ROOT / "cursor_mcp_settings.json"
    with open(settings_file, "w") as f:
        json.dump(stdio_config, f, indent=2)
    
    print_success(f"Sample configuration saved to {settings_file}")
    print("Copy these settings to your Cursor configuration to enable the integration.")
    
    if sys.platform == 'win32':
        print("\nOn Windows, the Cursor settings file is typically located at:")
        print(r"%APPDATA%\Cursor\settings.json")
    elif sys.platform == 'darwin':
        print("\nOn macOS, the Cursor settings file is typically located at:")
        print("~/Library/Application Support/Cursor/settings.json")
    else:
        print("\nOn Linux, the Cursor settings file is typically located at:")
        print("~/.config/Cursor/settings.json")

def start_knowledge_base_server():
    """Start the Dawn of Anarchy Knowledge Base server."""
    print_header("Starting Knowledge Base Server")
    
    app_py = REPO_ROOT / "app.py"
    if not app_py.exists():
        print_error(f"Cannot find {app_py}")
        return None
    
    print_command(f"python {app_py}")
    
    # Start the server in a separate process
    try:
        server_process = subprocess.Popen(
            [sys.executable, str(app_py)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        
        # Wait a bit for the server to start
        time.sleep(2)
        
        # Check if the process is still running
        if server_process.poll() is not None:
            print_error("Failed to start the knowledge base server")
            stdout, stderr = server_process.communicate()
            print(f"stdout: {stdout}")
            print(f"stderr: {stderr}")
            return None
            
        print_success("Knowledge Base server started successfully")
        print(f"Server is running at http://localhost:5000")
        
        return server_process
    except Exception as e:
        print_error(f"Error starting knowledge base server: {e}")
        return None

def start_mcp_sse_server():
    """Start the MCP SSE server."""
    print_header("Starting MCP SSE Server")
    
    mcp_sse_py = REPO_ROOT / "mcp_sse_server.py"
    if not mcp_sse_py.exists():
        print_error(f"Cannot find {mcp_sse_py}")
        return None
    
    print_command(f"python {mcp_sse_py}")
    
    # Start the server in a separate process
    try:
        sse_process = subprocess.Popen(
            [sys.executable, str(mcp_sse_py)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        
        # Wait a bit for the server to start
        time.sleep(2)
        
        # Check if the process is still running
        if sse_process.poll() is not None:
            print_error("Failed to start the MCP SSE server")
            stdout, stderr = sse_process.communicate()
            print(f"stdout: {stdout}")
            print(f"stderr: {stderr}")
            return None
            
        print_success("MCP SSE server started successfully")
        print(f"Server is running at http://localhost:8765")
        
        return sse_process
    except Exception as e:
        print_error(f"Error starting MCP SSE server: {e}")
        return None

def show_example_cursor_queries():
    """Show example queries that can be used in Cursor."""
    print_header("Example Queries for Cursor")
    
    examples = [
        "How do I implement product metafields in Dawn of Anarchy?",
        "Can you search the Dawn of Anarchy documentation for information about GraphQL mutations?",
        "Show me a Python code example for creating a product in Dawn of Anarchy",
        "What's the best way to handle inventory updates in Dawn of Anarchy?",
        "Use the query_knowledge_base tool to find out how to implement webhooks in Dawn of Anarchy."
    ]
    
    print("After setting up the MCP integration in Cursor, you can ask Claude questions about Dawn of Anarchy:")
    
    for i, example in enumerate(examples, 1):
        print(f"\n{i}. {example}")
    
    print("\nCursor will automatically route these questions to the Dawn of Anarchy Knowledge Base through MCP.")

def main():
    """Run the demo."""
    print_header("Dawn of Anarchy Knowledge Base - Cursor MCP Integration Demo")
    
    if not check_prerequisites():
        print_error("Please install all prerequisites before continuing")
        return
    
    # Generate Cursor settings
    generate_cursor_settings()
    
    # Ask if the user wants to start the servers
    start_servers = input("\nDo you want to start the Knowledge Base and MCP servers? (y/n): ").lower() == 'y'
    
    server_process = None
    sse_process = None
    
    if start_servers:
        # Start the servers
        server_process = start_knowledge_base_server()
        if server_process:
            sse_process = start_mcp_sse_server()
        
        # Open the knowledge base in a browser
        if server_process:
            time.sleep(1)
            open_browser = input("\nDo you want to open the Knowledge Base in your browser? (y/n): ").lower() == 'y'
            if open_browser:
                webbrowser.open("http://localhost:5000")
    
    # Show example queries
    show_example_cursor_queries()
    
    # Keep the servers running until the user presses Enter
    if server_process or sse_process:
        input("\nPress Enter to stop the servers and exit...\n")
        
        # Clean up
        if server_process:
            print("Stopping Knowledge Base server...")
            server_process.terminate()
            server_process.wait()
            
        if sse_process:
            print("Stopping MCP SSE server...")
            sse_process.terminate()
            sse_process.wait()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDemo terminated by user")
    except Exception as e:
        print_error(f"Error in demo: {e}")
    finally:
        # Make sure we clean up any child processes
        for proc in [p for p in subprocess.Popen('tasklist' if sys.platform == 'win32' else 'ps', shell=True).children()]:
            try:
                proc.terminate()
            except:
                pass 