# Dawn of Anarchy Knowledge Base

A comprehensive API documentation and knowledge base system with AI-powered search and assistance capabilities.

## Features

- Structured API documentation with syntax highlighting
- AI assistant powered by Ollama for answering questions
- Search functionality across all documentation
- Role-specific content for different user types (developers, store owners, users)
- Responsive design for desktop and mobile devices
- Model Context Protocol (MCP) integration for AI access in Cursor

## Requirements

- Python 3.8+
- Ollama (for AI Assistant functionality, optional)

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/dawn-of-anarchy-knowledge-base.git
   cd dawn-of-anarchy-knowledge-base-py
   ```

2. Create a virtual environment and activate it:
   ```bash
   python -m venv venv
   # On Windows
   venv\Scripts\activate
   # On macOS/Linux
   source venv/bin/activate
   ```

3. Install the dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. (Optional) Install and run Ollama for AI assistant functionality:
   - Follow instructions at [Ollama's website](https://ollama.ai/) to install
   - Run Ollama with a compatible model like Llama 3
   ```bash
   ollama run llama3
   ```

## Usage

1. Start the application:
   ```bash
   python app.py
   ```

2. Open your browser and navigate to:
   ```
   http://localhost:5000
   ```

3. Browse the API documentation, search for specific topics, or ask questions to the AI assistant.

## Environment Variables

The application supports the following environment variables:

- `OLLAMA_ENDPOINT`: URL for the Ollama API (default: `http://localhost:11434/api/generate`)
- `OLLAMA_MODEL`: Model to use for generating responses (default: `llama3:latest`)
- `ANARCHY_KB_URL`: URL of the knowledge base server (default: `http://localhost:5000`)
- `ANARCHY_KB_API_KEY`: API key for accessing the knowledge base (default: `dev-api-key`)
- `MCP_SSE_HOST`: Host for the MCP SSE server (default: `127.0.0.1`)
- `MCP_SSE_PORT`: Port for the MCP SSE server (default: `8765`)

## Model Context Protocol (MCP) Integration

The Dawn of Anarchy Knowledge Base implements the Model Context Protocol, allowing AI systems like Claude to access the knowledge base programmatically through Cursor during development.

### MCP Server Types

The knowledge base provides two types of MCP servers:

1. **stdio Transport Server**: Runs locally and communicates via stdout.
   ```bash
   python -m dawn-of-anarchy-knowledge-base-py.mcp_server
   ```

2. **SSE Transport Server**: Can run locally or remotely, communicating over the network.
   ```bash
   python dawn-of-anarchy-knowledge-base-py/mcp_sse_server.py [host:port]
   ```

### MCP Cursor Integration

To use the Dawn of Anarchy Knowledge Base through MCP in Cursor:

1. **stdio Transport Setup**:
   Add the following to your Cursor settings:
   ```json
   {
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
   ```

2. **SSE Transport Setup**:
   Start the SSE server and add the following to your Cursor settings:
   ```json
   {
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
   ```

Once configured, you can query the knowledge base directly from Cursor by asking questions about Dawn of Anarchy in the chat. For detailed documentation, see the MCP API Reference in the knowledge base.

## Adding Documentation

Documentation is stored as JSON files in the `data/` directory. Each file follows this structure:

```json
{
  "title": "API Documentation Title",
  "description": "Brief description of the API",
  "sections": [
    {
      "heading": "Section Heading",
      "content": "<p>HTML content for the section</p>"
    }
  ],
  "response_fields": [
    {"name": "field_name", "type": "string", "description": "Field description"}
  ],
  "code_examples": [
    {
      "title": "Example Title",
      "language": "graphql",
      "code": "query { ... }"
    }
  ],
  "user_content": "Content specific to API users",
  "owner_content": "Content specific to store owners",
  "dev_content": "Content specific to developers"
}
```

## License

This project is licensed under the MIT License - see the LICENSE file for details. 