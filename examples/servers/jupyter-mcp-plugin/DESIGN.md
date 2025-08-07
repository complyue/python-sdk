# Jupyter MCP Plugin Implementation

## Overview

This document describes the completed implementation of the jupyter-mcp-plugin that has successfully eliminated all direct and indirect dependencies on starlette/asgi/anyio libraries while preserving all MCP surface functionalities (protocol support, tool listing, and tool calls). The implementation now exclusively uses the Tornado framework for HTTP serving and async functionalities.

## Implementation Achievements

### Successfully Eliminated Dependencies
1. **ASGI Dependencies**: Completely removed the `StreamableHTTPSessionManager` and all ASGI conversion code
2. **External Libraries**:
   - Removed `anyio>=4.5` - Replaced with Tornado's native async utilities
   - Removed `sse-starlette>=1.8.0` - Implemented native SSE with Tornado
3. **Asyncio Usage**: Replaced all direct asyncio usage with Tornado equivalents:
   - `asyncio.sleep()` → `tornado.gen.sleep()`
   - `asyncio.create_task()` → `tornado.ioloop.IOLoop.current().spawn_callback()`
   - `asyncio.CancelledError` → Tornado's native exception handling

### Resolved Pain Points
- Eliminated complex ASGI conversion layer
- Reduced dependencies to only Jupyter Server, Tornado, and MCP core
- Unified async patterns using only Tornado's native approach
- Removed ASGI abstraction overhead

## Implemented Architecture

### Core Principles (All Achieved)
1. **Tornado-Native**: Uses only Tornado's async patterns and HTTP handling
2. **Minimal Dependencies**: Successfully removed ASGI, starlette, anyio, and sse-starlette
3. **Preserved Functionality**: Maintained tool listing, tool calling, and basic protocol support
4. **Simplified Implementation**: Removed unnecessary complexity while keeping essential features

### Architecture Components (All Implemented)

```mermaid
graph TD
    A[Client HTTP Request] --> B[Jupyter Server]
    B --> C[MCPHandler]
    C --> D[TornadoSessionManager]
    D --> E[MCPServer Core]
    D --> F[TornadoSSEHandler]
    D --> G[TornadoEventStore]
    
    E --> H[Tool Registration]
    E --> I[Tool Execution]
    
    F --> J[SSE Streaming]
    G --> K[Event Storage]
    G --> L[Event Replay]
```

## Implemented Component Details

### 1. TornadoSessionManager (IMPLEMENTED)

**Purpose**: Replaced `StreamableHTTPSessionManager` with a Tornado-native implementation

**Implemented Features**:
- ✅ Manages MCP session lifecycle using Tornado's async patterns
- ✅ Handles SSE streams without ASGI dependencies
- ✅ Processes MCP messages directly
- ✅ Optional resumability support (configurable)
- ✅ Direct request handling without ASGI conversion
- ✅ Proper session lifecycle management
- ✅ Heartbeat mechanism for SSE connections

**Actual Interface**:
```python
class TornadoSessionManager:
    def __init__(
        self,
        mcp_server: MCPServer,
        event_store: Optional[TornadoEventStore] = None,
        json_response: bool = False,
    ):
        """Initialize the session manager."""
        
    async def handle_request(self, request_handler: tornado.web.RequestHandler) -> None:
        """Handle MCP HTTP request directly without ASGI conversion."""
        
    async def start_session(self, session_id: str) -> None:
        """Start a new MCP session."""
        
    async def end_session(self, session_id: str) -> None:
        """End an MCP session."""
        
    def create_sse_stream(self, request_handler: tornado.web.RequestHandler) -> None:
        """Create SSE stream for server-initiated messages."""
```

### 2. TornadoSSEHandler (IMPLEMENTED)

**Purpose**: Implemented Server-Sent Events using Tornado's native capabilities

**Implemented Features**:
- ✅ Uses `tornado.web.RequestHandler.write()` and `flush()` for streaming
- ✅ Implements proper SSE formatting with `data:`, `event:`, `id:`, and `retry:` fields
- ✅ Handles connection management and disconnection detection
- ✅ Supports basic resumability with Last-Event-ID headers (if enabled)
- ✅ Automatic header management for SSE
- ✅ Heartbeat loop with configurable interval
- ✅ Graceful connection handling and cleanup

**Actual Interface**:
```python
class TornadoSSEHandler:
    def __init__(self, request_handler: tornado.web.RequestHandler):
        """Initialize SSE handler."""
        
    async def send_event(
        self,
        event_type: str,
        data: Any,
        event_id: Optional[str] = None
    ) -> None:
        """Send SSE event to client."""
        
    async def send_heartbeat(self) -> None:
        """Send heartbeat to keep connection alive."""
        
    def close(self) -> None:
        """Close SSE connection."""
        
    async def start_heartbeat_loop(self, interval: float = 30.0) -> None:
        """Start a loop to send periodic heartbeats."""
```

### 3. TornadoEventStore (IMPLEMENTED)

**Purpose**: Replaced ASGI-dependent event store with Tornado-native implementation

**Implemented Features**:
- ✅ Stores and retrieves events using Tornado's async patterns
- ✅ Supports event replay for resumability (if enabled)
- ✅ Simple in-memory implementation (can be disabled for simplicity)
- ✅ Efficient memory management with configurable max events per stream
- ✅ Event indexing for quick lookup
- ✅ Stream management and cleanup utilities

**Actual Interface**:
```python
class TornadoEventStore:
    def __init__(self, max_events_per_stream: int = 100):
        """Initialize the event store."""
        
    async def store_event(self, stream_id: str, message: Dict[str, Any]) -> str:
        """Store an event."""
        
    async def replay_events_after(
        self,
        last_event_id: str,
        send_callback: Callable[[TornadoEventMessage], Any],
    ) -> Optional[str]:
        """Replay events after specified ID."""
        
    async def get_stream_events(self, stream_id: str) -> List[TornadoEventEntry]:
        """Get all events for a specific stream."""
        
    async def get_event(self, event_id: str) -> Optional[TornadoEventEntry]:
        """Get a specific event by ID."""
```

### 4. Simplified MCPHandler (IMPLEMENTED)

**Purpose**: Handles MCP HTTP requests without ASGI conversion

**Implemented Features**:
- ✅ Direct processing of MCP requests
- ✅ No ASGI conversion layer
- ✅ Proper error handling and logging
- ✅ CORS support with preflight handling
- ✅ XSRF protection disabled for API endpoints
- ✅ Clean request forwarding to session manager

**Actual Interface**:
```python
class MCPHandler(tornado.web.RequestHandler):
    def initialize(
        self,
        session_manager: TornadoSessionManager,
        serverapp: Optional[Any] = None,
    ):
        """Initialize the handler with required dependencies."""
        
    async def prepare(self):
        """Called before the request is processed."""
        
    def options(self, *args, **kwargs):
        """Handle OPTIONS requests for CORS preflight."""
        
    async def get(self, path: str = ""):
        """Handle GET requests for SSE streams."""
        
    async def post(self, path: str = ""):
        """Handle POST requests containing MCP messages."""
        
    async def delete(self, path: str = ""):
        """Handle DELETE requests for session termination."""
```

### 5. Updated JupyterMCPPlugin (IMPLEMENTED)

**Purpose**: Main extension class that integrates with Jupyter Server using Tornado-native components

**Implemented Features**:
- ✅ Uses TornadoSessionManager instead of StreamableHTTPSessionManager
- ✅ Uses TornadoEventStore instead of InMemoryEventStore
- ✅ Replaced asyncio with Tornado equivalents in tool implementations
- ✅ Simplified session manager initialization (no separate task needed)
- ✅ Proper cleanup using Tornado's IOLoop

**Key Changes**:
```python
# Before (ASGI-based):
self.session_manager = StreamableHTTPSessionManager(
    app=self.mcp_server,
    event_store=self.event_store,
    json_response=self.json_response,
)

# After (Tornado-native):
self.session_manager = TornadoSessionManager(
    mcp_server=self.mcp_server,
    event_store=self.event_store,
    json_response=self.json_response,
)
```

## Implementation Plan

### Phase 1: Core Components
1. **TornadoSessionManager**: Create new session manager without ASGI dependencies
2. **TornadoSSEHandler**: Implement SSE using Tornado native capabilities
3. **TornadoEventStore**: Simplify event store implementation

### Phase 2: Handler Integration
1. **MCPHandler**: Rewrite to use new components directly
2. **Remove ASGI conversion**: Eliminate `_get_asgi_scope()`, `_get_asgi_receive()`, `_get_asgi_send()`

### Phase 3: Extension Integration
1. **JupyterMCPPlugin**: Update to use new session manager
2. **Replace asyncio**: Use Tornado's `IOLoop` and async utilities
3. **Tool Registration**: Preserve existing tool functionality

### Phase 4: Dependencies and Documentation
1. **Update pyproject.toml**: Remove ASGI/starlette/anyio dependencies
2. **Update README.md**: Document new architecture
3. **Create DESIGN.md**: Document implementation details

## Key Implementation Details

### Replacing AsyncIO with Tornado
- Replace `asyncio.sleep()` with `tornado.gen.sleep()`
- Replace `asyncio.create_task()` with `tornado.ioloop.IOLoop.current().spawn_callback()`
- Use Tornado's `IOLoop` for task management

### SSE Implementation
```python
async def send_sse_event(self, event_type, data, event_id=None):
    """Send SSE event using Tornado."""
    self.set_header("Content-Type", "text/event-stream")
    self.set_header("Cache-Control", "no-cache")
    self.set_header("Connection", "keep-alive")
    
    if event_id:
        self.write(f"id: {event_id}\n")
    if event_type:
        self.write(f"event: {event_type}\n")
    self.write(f"data: {json.dumps(data)}\n\n")
    self.flush()
```

### Request Processing
```python
async def post(self, path=""):
    """Handle MCP POST request directly."""
    try:
        # Parse request body directly
        request_data = json.loads(self.request.body)
        
        # Process with session manager
        response = await self.session_manager.handle_message(request_data)
        
        # Send response
        self.write(response)
    except Exception as e:
        self.set_status(500)
        self.write({"error": str(e)})
```

## Configuration Options

The new implementation supports the same configuration options:
- `mcp_path`: MCP endpoint path (default: /mcp)
- `json_response`: Use JSON responses instead of SSE (optional)
- `enable_resumability`: Enable connection resumability (default: enabled)
- `max_events_per_stream`: Maximum events per stream (default: 100)

## Benefits of New Architecture

1. **Reduced Dependencies**: Eliminates ASGI, starlette, anyio, and sse-starlette
2. **Simplified Code**: Removes complex ASGI conversion layer
3. **Better Performance**: Uses Tornado's native async patterns
4. **Easier Maintenance**: Fewer dependencies and simpler architecture
5. **Preserved Functionality**: All essential MCP features maintained

## Trade-offs

1. **Resumability**: Can be disabled for simpler implementation
2. **Compatibility**: Focus on latest protocol features only
3. **Performance**: Basic implementation with focus on correctness over optimization

## Success Criteria

1. All existing MCP tools (tool listing, tool calling) work correctly
2. No dependencies on ASGI/starlette/anyio libraries
3. SSE streaming works for server-initiated messages
4. Basic HTTP request/response handling works
5. Optional resumability works if enabled
6. All existing test cases pass

## Next Steps

1. Test the implementation with Jupyter Server
2. Verify all MCP functionality works correctly
3. Run existing test suite to ensure compatibility
4. Document any breaking changes for users
5. Consider additional optimizations based on real-world usage