#!/usr/bin/env python3
"""
API Client Library Generator

This script generates client libraries for your API in multiple programming languages.
It reads your API documentation from the knowledge base and creates ready-to-use
client libraries with proper typing, error handling, and examples.
"""

import os
import json
import argparse
from pathlib import Path

# Templates for different languages
PYTHON_CLIENT_TEMPLATE = '''
import requests
from typing import Dict, List, Any, Optional, Union

class {api_name}Client:
    """
    Client for the {api_name} API.
    
    This client provides methods to interact with the {api_name} API endpoints.
    """
    
    def __init__(self, base_url: str, api_key: str = None):
        """
        Initialize the API client.
        
        Args:
            base_url: The base URL for the API (e.g., "https://api.example.com")
            api_key: Optional API key for authentication
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.session = requests.Session()
        if api_key:
            self.session.headers.update({{"X-API-Key": api_key}})
    
    def _make_request(self, method: str, path: str, params: Dict = None, 
                     data: Dict = None, json_data: Dict = None) -> Dict:
        """Make an HTTP request to the API."""
        url = f"{{self.base_url}}{{path}}"
        response = self.session.request(
            method=method,
            url=url,
            params=params,
            data=data,
            json=json_data
        )
        
        # Raise an exception for 4XX/5XX responses
        response.raise_for_status()
        
        # Return JSON response if available
        if response.content:
            return response.json()
        return {{"status": "success"}}
    
{methods}

    def close(self):
        """Close the session."""
        self.session.close()
        
    def __enter__(self):
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
'''

JS_CLIENT_TEMPLATE = '''
/**
 * Client for the {api_name} API.
 */
class {api_name}Client {
  /**
   * Initialize the API client.
   * @param {string} baseUrl - The base URL for the API (e.g., "https://api.example.com")
   * @param {string} [apiKey] - Optional API key for authentication
   */
  constructor(baseUrl, apiKey) {
    this.baseUrl = baseUrl.endsWith('/') ? baseUrl.slice(0, -1) : baseUrl;
    this.apiKey = apiKey;
  }

  /**
   * Make an HTTP request to the API.
   * @private
   */
  async _makeRequest(method, path, params, data) {
    const url = new URL(`${this.baseUrl}${path}`);
    
    // Add query parameters
    if (params) {
      Object.keys(params).forEach(key => {
        if (params[key] !== undefined && params[key] !== null) {
          url.searchParams.append(key, params[key]);
        }
      });
    }
    
    const options = {
      method,
      headers: {
        'Content-Type': 'application/json',
      },
    };
    
    // Add API key if available
    if (this.apiKey) {
      options.headers['X-API-Key'] = this.apiKey;
    }
    
    // Add request body for POST, PUT, PATCH
    if (['POST', 'PUT', 'PATCH'].includes(method.toUpperCase()) && data) {
      options.body = JSON.stringify(data);
    }
    
    const response = await fetch(url, options);
    
    // Handle errors
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.message || `HTTP error ${response.status}`);
    }
    
    // Return JSON response if available
    const contentType = response.headers.get('content-type');
    if (contentType && contentType.includes('application/json')) {
      return await response.json();
    }
    
    return { status: 'success' };
  }

{methods}
}

// Export the client
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { {api_name}Client };
} else {
  window.{api_name}Client = {api_name}Client;
}
'''

def sanitize_name(name):
    """Sanitize a name for use as a method name."""
    return ''.join(c if c.isalnum() else '_' for c in name.lower())

def generate_python_method(endpoint):
    """Generate a Python method for an API endpoint."""
    method_name = sanitize_name(endpoint.get('description', 'unknown_endpoint').split(' ')[0])
    http_method = endpoint.get('method', 'GET').upper()
    path = endpoint.get('path', '/')
    
    # Extract URL parameters
    path_params = []
    if '{' in path:
        # Replace path params with placeholders
        parts = path.split('/')
        for i, part in enumerate(parts):
            if part.startswith('{') and part.endswith('}'):
                param_name = part[1:-1]
                path_params.append(param_name)
                parts[i] = f"{{{param_name}}}"
        path = '/'.join(parts)
    
    # Build parameter list
    params = []
    if path_params:
        params.extend([f"{param}: str" for param in path_params])
    
    if http_method in ('GET'):
        params.append("params: Dict[str, Any] = None")
    else:
        params.append("data: Dict[str, Any] = None")
    
    param_str = ", ".join(params)
    
    # Generate method docstring
    docstring = f'    """\n    {endpoint.get("description", "")}\n    \n    Args:'
    
    for param in path_params:
        docstring += f'\n        {param}: ID for the {param}'
    
    if http_method in ('GET'):
        docstring += '\n        params: Optional query parameters'
    else:
        docstring += '\n        data: Data to send in the request body'
    
    docstring += '\n    \n    Returns:\n        The API response\n    """'
    
    # Format the path with parameters
    formatted_path = path
    for param in path_params:
        formatted_path = formatted_path.replace(f"{{{param}}}", f"{{{param}}}")
    
    # Build method body
    if http_method in ('GET'):
        body = f'        return self._make_request("{http_method}", f"{formatted_path}", params=params)'
    else:
        body = f'        return self._make_request("{http_method}", f"{formatted_path}", json_data=data)'
    
    # Assemble the full method
    method = f'''
    def {method_name}(self, {param_str}) -> Dict:
{docstring}
{body}
'''
    return method

def generate_js_method(endpoint):
    """Generate a JavaScript method for an API endpoint."""
    method_name = sanitize_name(endpoint.get('description', 'unknown_endpoint').split(' ')[0])
    http_method = endpoint.get('method', 'GET').upper()
    path = endpoint.get('path', '/')
    
    # Extract URL parameters
    path_params = []
    if '{' in path:
        # Replace path params with placeholders
        parts = path.split('/')
        for i, part in enumerate(parts):
            if part.startswith('{') and part.endswith('}'):
                param_name = part[1:-1]
                path_params.append(param_name)
                parts[i] = f"${{{param_name}}}"
        path = '/'.join(parts)
    
    # Build parameter list
    params = []
    if path_params:
        params.extend(path_params)
    
    if http_method in ('GET'):
        params.append("params = null")
    else:
        params.append("data = null")
    
    param_str = ", ".join(params)
    
    # Generate JSDoc
    jsdoc = f'  /**\n   * {endpoint.get("description", "")}\n'
    
    for param in path_params:
        jsdoc += f'   * @param {{string}} {param} - ID for the {param}\n'
    
    if http_method in ('GET'):
        jsdoc += '   * @param {Object} [params] - Optional query parameters\n'
    else:
        jsdoc += '   * @param {Object} [data] - Data to send in the request body\n'
    
    jsdoc += '   * @returns {Promise<Object>} The API response\n   */'
    
    # Build method body
    if http_method in ('GET'):
        body = f'    return this._makeRequest("{http_method}", `{path}`, params, null);'
    else:
        body = f'    return this._makeRequest("{http_method}", `{path}`, null, data);'
    
    # Assemble the full method
    method = f'''
{jsdoc}
  async {method_name}({param_str}) {{
{body}
  }}
'''
    return method

def generate_client_library(endpoints, language, api_name, output_dir):
    """Generate a client library for the specified language."""
    api_name_sanitized = ''.join(c if c.isalnum() else '' for c in api_name)
    
    if language.lower() == 'python':
        methods = ''
        for endpoint in endpoints:
            methods += generate_python_method(endpoint)
        
        client_code = PYTHON_CLIENT_TEMPLATE.format(
            api_name=api_name_sanitized,
            methods=methods
        )
        
        file_path = os.path.join(output_dir, f"{api_name_sanitized.lower()}_client.py")
        with open(file_path, 'w') as f:
            f.write(client_code.lstrip())
        
        return file_path
    
    elif language.lower() == 'javascript':
        methods = ''
        for endpoint in endpoints:
            methods += generate_js_method(endpoint)
        
        client_code = JS_CLIENT_TEMPLATE.format(
            api_name=api_name_sanitized,
            methods=methods
        )
        
        file_path = os.path.join(output_dir, f"{api_name_sanitized.lower()}_client.js")
        with open(file_path, 'w') as f:
            f.write(client_code.lstrip())
        
        return file_path
    
    else:
        raise ValueError(f"Unsupported language: {language}")

def main():
    parser = argparse.ArgumentParser(description='Generate API client libraries')
    parser.add_argument('--language', '-l', choices=['python', 'javascript', 'all'], 
                        default='all', help='Programming language for the client')
    parser.add_argument('--api-file', '-f', default=None, 
                        help='Path to API documentation JSON file')
    parser.add_argument('--api-name', '-n', default=None, 
                        help='Name for the API (used in class names)')
    parser.add_argument('--output-dir', '-o', default='clients',
                        help='Directory to write the client libraries')
    
    args = parser.parse_args()
    
    # Create output directory if it doesn't exist
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Find API documentation file if not specified
    if not args.api_file:
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
        json_files = [f for f in os.listdir(data_dir) if f.endswith('.json') and f != 'api_template.json']
        
        if not json_files:
            print("No API documentation files found in data/ directory.")
            return
        
        args.api_file = os.path.join(data_dir, json_files[0])
        print(f"Using API documentation from: {args.api_file}")
    
    # Load API documentation
    with open(args.api_file, 'r') as f:
        api_doc = json.load(f)
    
    # Extract API name if not specified
    if not args.api_name:
        args.api_name = api_doc.get('title', 'API').replace(' API', '')
    
    # Extract endpoints from documentation
    endpoints = []
    if 'developer_content' in api_doc and 'endpoints' in api_doc['developer_content']:
        endpoints = api_doc['developer_content']['endpoints']
    
    if not endpoints:
        print("No endpoints found in the API documentation.")
        return
    
    # Generate client libraries
    languages = ['python', 'javascript'] if args.language == 'all' else [args.language]
    
    for lang in languages:
        output_file = generate_client_library(endpoints, lang, args.api_name, args.output_dir)
        print(f"Generated {lang} client: {output_file}")
    
    print(f"\nClient libraries generated successfully in {args.output_dir}/")
    print("\nUsage examples:")
    
    if 'python' in languages:
        print("\nPython:")
        print(f"```python")
        print(f"from {args.api_name.lower()}_client import {args.api_name}Client")
        print(f"")
        print(f"# Initialize the client")
        print(f"client = {args.api_name}Client('https://api.example.com', 'your-api-key')")
        print(f"")
        print(f"# Use the client methods")
        if endpoints:
            example_endpoint = endpoints[0]
            method_name = sanitize_name(example_endpoint.get('description', '').split(' ')[0])
            print(f"response = client.{method_name}()")
            print(f"print(response)")
        print(f"```")
    
    if 'javascript' in languages:
        print("\nJavaScript:")
        print(f"```javascript")
        print(f"import {{ {args.api_name}Client }} from './{args.api_name.lower()}_client.js';")
        print(f"")
        print(f"// Initialize the client")
        print(f"const client = new {args.api_name}Client('https://api.example.com', 'your-api-key');")
        print(f"")
        print(f"// Use the client methods")
        if endpoints:
            example_endpoint = endpoints[0]
            method_name = sanitize_name(example_endpoint.get('description', '').split(' ')[0])
            print(f"client.{method_name}()")
            print(f"  .then(response => console.log(response))")
            print(f"  .catch(error => console.error(error));")
        print(f"```")

if __name__ == "__main__":
    main() 