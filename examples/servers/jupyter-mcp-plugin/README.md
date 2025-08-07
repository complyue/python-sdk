# Jupyter MCP Plugin

A Jupyter Server plugin that provides MCP (Model Context Protocol) functionality through a native Tornado implementation, allowing AI assistants and other tools to interact with Jupyter environments via HTTP without ASGI dependencies.

## Features

- **Jupyter Server Integration**: Seamlessly integrates with Jupyter Server as a plugin
- **Native Tornado Implementation**: No ASGI, starlette, anyio, or sse-starlette dependencies
- **Tornado Web Framework**: Built on Jupyter's native Tornado web framework
- **Resumability Support**: Optional event store for resuming connections after disconnections
- **Jupyter-Specific Tools**: Includes tools for interacting with Jupyter notebooks and environment
- **CORS Support**: Configurable CORS headers for cross-origin requests
- **Flexible Configuration**: Configurable through Jupyter server configuration

## Installation

Install the plugin using pip:

```bash
pip install -e .
```

Or using uv:

```bash
uv pip install -e .
```

## Configuration

Add the plugin to your `jupyter_server_config.py`:

```python
c.ServerApp.jpserver_extensions = {
    "jupyter_mcp_plugin": True,
}
```
# Optional configuration
c.JupyterMCPPlugin = {
    "mcp_path": "/mcp",  # URL path for MCP endpoints
    "json_response": False,  # Use JSON responses instead of SSE streams
    "enable_resumability": True,  # Enable connection resumability
    "max_events_per_stream": 100,  # Maximum events to store per stream
}
```

## Usage

### Starting Jupyter Server with the Plugin

```bash
jupyter lab --config jupyter_server_config.py --no-browser --IdentityProvider.token=""
```

### Available Tools

The plugin provides the following MCP tools:

#### 1. start-notification-stream

Sends a stream of notifications with configurable count and interval.

**Parameters:**
- `interval`: Time between notifications in seconds (e.g., 1.0)
- `count`: Number of notifications to send (e.g., 5)
- `caller`: Identifier string for the caller

**Example:**
```json
{
  "method": "tools/call",
  "params": {
    "name": "start-notification-stream",
    "arguments": {
      "interval": 1.0,
      "count": 5,
      "caller": "test-client"
    }
  }
}
```

#### 2. list-notebooks

Lists available notebooks in the Jupyter environment.

**Parameters:**
- None

**Example:**
```json
{
  "method": "tools/call",
  "params": {
    "name": "list-notebooks",
    "arguments": {}
  }
}
```

### API Endpoints

The plugin exposes MCP endpoints at the configured path (default: `/mcp`):

- `POST /mcp` - Send MCP requests and receive responses via SSE streams
- `GET /mcp` - Establish SSE stream for server-initiated messages
- `DELETE /mcp` - Terminate MCP session

### Resumability Support

When resumability is enabled, clients can reconnect and resume streams using the `Last-Event-ID` header:

```http
GET /mcp HTTP/1.1
Host: localhost:8888
Accept: text/event-stream
Last-Event-ID: event-123
```

## Client Integration

### Using TypeScript SDK

```typescript
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

const transport = new StreamableHTTPClientTransport(
  new URL("http://localhost:8888/mcp")
);

const client = new Client(
  {
    name: "jupyter-mcp-client",
    version: "1.0.0",
  },
  {
    capabilities: {},
  }
);

await client.connect(transport);
```

### Using curl

```bash
# Start a notification stream
curl -X POST http://localhost:8888/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
      "name": "start-notification-stream",
      "arguments": {
        "interval": 1.0,
        "count": 3,
        "caller": "curl-client"
      }
    },
    "id": 1
  }'

# List notebooks
curl -X POST http://localhost:8888/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
      "name": "list-notebooks",
      "arguments": {}
    },
    "id": 2
  }'
```

## Development

### Setting up Development Environment

```bash
# Clone the repository
git clone <repository-url>
cd examples/servers/jupyter-mcp-plugin

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
uv pip install -e ".[dev]"

# Install in development mode
pip install -e .
```

### Running Tests

```bash
# Run tests with pytest
uv run pytest

# Run with coverage
uv run pytest --cov=jupyter_mcp_plugin
```

### Code Quality

```bash
# Format code
uv run ruff format .

# Lint code
uv run ruff check .

# Type checking
uv run pyright
```

## Architecture

The plugin consists of the following main components:

1. **JupyterMCPPlugin** - Main extension class that integrates with Jupyter Server
2. **MCPHandler** - Tornado request handler that processes MCP HTTP requests
3. **TornadoSessionManager** - Manages MCP sessions and event streaming using native Tornado
4. **TornadoEventStore** - Provides resumability support through event storage
5. **TornadoSSEHandler** - Handles Server-Sent Events using native Tornado capabilities
6. **MCPServer** - Core MCP server implementation with registered tools

### Request Flow

1. HTTP request arrives at Jupyter Server
2. Tornado routes request to MCPHandler
3. MCPHandler forwards request directly to TornadoSessionManager
4. Session manager processes request and returns response
5. Response is sent directly to client without ASGI conversion

## Security Considerations

- **CORS Configuration**: The plugin allows cross-origin requests by default. Restrict origins in production.
- **Session Management**: Sessions are tracked and can be terminated explicitly.
- **Event Storage**: In-memory event store is used for demonstration. Use persistent storage in production.
- **Input Validation**: All inputs should be validated before processing.

## Troubleshooting

### Common Issues

1. **Plugin not loading**: Ensure the plugin is properly installed and enabled in `jupyter_server_config.py`
2. **CORS errors**: Check that the client includes proper headers and that CORS is configured correctly
3. **Connection timeouts**: Ensure the Jupyter Server is running and accessible at the configured URL

### Debug Logging

Enable debug logging by setting the log level in your Jupyter configuration:

```python
import logging
logging.getLogger("jupyter_mcp_plugin").setLevel(logging.DEBUG)
```

### Checking Plugin Status

```bash
# Check installed extensions
jupyter server extension list

# Check Jupyter logs
jupyter lab --debug
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Run the test suite
6. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- Based on the MCP StreamableHTTP example from the Model Context Protocol project
- Built with Jupyter Server and Tornado web framework
- Refactored to eliminate ASGI dependencies following the tornado-mcp-server pattern
- Inspired by the growing ecosystem of AI tools and assistants
