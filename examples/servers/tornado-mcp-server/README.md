# Tornado MCP Server

A standalone Tornado-based MCP (Model Context Protocol) server that provides MCP functionality through a native Tornado HTTP transport, allowing AI assistants and other tools to interact with the server via HTTP without any Jupyter, ASGI, or other external dependencies.

## Features

- **Pure Tornado Implementation**: No ASGI, Starlette, or anyio dependencies
- **Native HTTP Transport**: Supports HTTP-based communication with MCP servers using streaming
- **Tornado-Native Components**: Built entirely on Tornado web framework with native async patterns
- **Resumability Support**: Optional event store for resuming connections after disconnections
- **File System Tools**: Includes tools for interacting with the local file system
- **CORS Support**: Configurable CORS headers for cross-origin requests
- **Flexible Configuration**: Configurable through command-line arguments

## Installation

Install the package using pip:

```bash
pip install -e .
```

Or using uv:

```bash
uv pip install -e .
```

## Usage

### Starting the Server

```bash
# Start with default settings
python start_server.py

# Start with custom port
python start_server.py --port 8080

# Start with custom MCP path
python start_server.py --mcp-path /api/mcp

# Start with JSON responses instead of SSE streams
python start_server.py --json-response

# Start without resumability
python start_server.py --no-resumability

# Start with custom event limit
python start_server.py --max-events 200
```

### Available Tools

The server provides the following MCP tools:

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

#### 2. list-files

Lists files and directories in the current working directory.

**Parameters:**
- None

**Example:**
```json
{
  "method": "tools/call",
  "params": {
    "name": "list-files",
    "arguments": {}
  }
}
```

### API Endpoints

The server exposes MCP endpoints at the configured path (default: `/mcp`):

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
    name: "tornado-mcp-client",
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

# List files
curl -X POST http://localhost:8888/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
      "name": "list-files",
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
cd examples/servers/tornado-mcp-server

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
uv run pytest --cov=tornado_mcp_server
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

The server consists of the following main components:

1. **TornadoMCPServer** - Main server class that manages the Tornado application
2. **MCPHandler** - Tornado request handler that processes MCP HTTP requests directly
3. **TornadoSessionManager** - Manages MCP sessions and event streaming using Tornado-native patterns
4. **TornadoSSEHandler** - Handles Server-Sent Events using Tornado's native capabilities
5. **TornadoEventStore** - Provides resumability support through event storage
6. **MCPServer** - Core MCP server implementation with registered tools

### Request Flow

1. HTTP request arrives at Tornado server
2. Tornado routes request to MCPHandler
3. MCPHandler forwards request directly to TornadoSessionManager
4. Session manager processes request and returns response
5. Response is sent to client via HTTP response or SSE stream

## Security Considerations

- **CORS Configuration**: The server allows cross-origin requests by default. Restrict origins in production.
- **Session Management**: Sessions are tracked and can be terminated explicitly.
- **Event Storage**: In-memory event store is used for demonstration. Use persistent storage in production.
- **Input Validation**: All inputs should be validated before processing.

## Troubleshooting

### Common Issues

1. **Server not starting**: Ensure all dependencies are installed and there are no port conflicts
2. **CORS errors**: Check that the client includes proper headers and that CORS is configured correctly
3. **Connection timeouts**: Ensure the server is running and accessible at the configured URL

### Debug Logging

Enable debug logging by setting the log level:

```python
import logging
logging.getLogger("tornado_mcp_server").setLevel(logging.DEBUG)
```

### Checking Server Status

```bash
# Check if server is running
curl http://localhost:8888/mcp -X OPTIONS

# Check server logs
python start_server.py --verbose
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
- Built with Tornado web framework
- Inspired by the growing ecosystem of AI tools and assistants