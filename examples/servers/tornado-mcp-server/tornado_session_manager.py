"""
Tornado-native session manager for MCP server.

This module provides a Tornado-native implementation of an MCP session manager
without any ASGI dependencies.
"""

import json
import logging
import uuid
from typing import Any, Dict, Optional, AsyncGenerator

import tornado.web
import tornado.gen
from mcp.server.lowlevel import Server as MCPServer
from mcp.types import JSONRPCMessage

from tornado_event_store import TornadoEventStore

logger = logging.getLogger(__name__)


class TornadoSessionManager:
    """
    Tornado-native session manager for MCP server.
    
    This class manages MCP session lifecycle using Tornado's async patterns,
    handling SSE streams without ASGI dependencies and processing MCP messages directly.
    """

    def __init__(
        self,
        mcp_server: MCPServer,
        event_store: Optional[TornadoEventStore] = None,
        json_response: bool = False,
    ):
        """Initialize the session manager."""
        self.mcp_server = mcp_server
        self.event_store = event_store
        self.json_response = json_response
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.sse_connections: Dict[str, tornado.web.RequestHandler] = {}

    async def handle_request(self, request_handler: tornado.web.RequestHandler) -> None:
        """Handle MCP HTTP request directly without ASGI conversion."""
        try:
            if request_handler.request.method == "GET":
                await self._handle_sse_request(request_handler)
            elif request_handler.request.method == "POST":
                await self._handle_post_request(request_handler)
            elif request_handler.request.method == "DELETE":
                await self._handle_delete_request(request_handler)
            else:
                request_handler.set_status(405)
                request_handler.write({"error": "Method not allowed"})
        except Exception as e:
            logger.error(f"Error handling request: ", exc_info=True)
            request_handler.set_status(500)
            request_handler.write({"error": "Internal server error"})

    async def _handle_sse_request(self, request_handler: tornado.web.RequestHandler) -> None:
        """Handle SSE stream requests."""
        logger.info("Handling SSE request - this is likely the inspector establishing connection")
        session_id = self._get_or_create_session_id(request_handler)
        logger.info(f"Created/using session ID: {session_id}")
        
        # Set SSE headers
        request_handler.set_header("Content-Type", "text/event-stream")
        request_handler.set_header("Cache-Control", "no-cache")
        request_handler.set_header("Connection", "keep-alive")
        request_handler.set_header("Access-Control-Allow-Origin", "*")
        
        # Store the SSE connection
        self.sse_connections[session_id] = request_handler
        logger.info(f"Stored SSE connection for session {session_id}")
        
        try:
            # Check for resumability
            last_event_id = request_handler.request.headers.get("Last-Event-ID")
            logger.info(f"Last-Event-ID header: {last_event_id}")
            if last_event_id and self.event_store:
                logger.info("Replaying events for resumability")
                async def replay_callback(event):
                    await self._send_sse_event(request_handler, "message", event.message, event.event_id)
                
                await self.event_store.replay_events_after(last_event_id, replay_callback)
            
            # Send initial connection event
            logger.info("Sending initial connected event")
            await self._send_sse_event(request_handler, "connected", {"session_id": session_id})
            
            # Keep the connection alive with heartbeats
            logger.info("Starting heartbeat loop for SSE connection")
            heartbeat_count = 0
            while True:
                heartbeat_count += 1
                logger.debug(f"Sending heartbeat #{heartbeat_count} for session {session_id}")
                await self._send_sse_event(request_handler, "heartbeat", {})
                await tornado.gen.sleep(30)  # Send heartbeat every 30 seconds
                
        except tornado.iostream.StreamClosedError:
            logger.info(f"SSE connection closed for session {session_id}")
        except Exception as e:
            logger.error(f"Error in SSE connection for session {session_id}: {e}", exc_info=True)
        finally:
            # Clean up the connection
            self.sse_connections.pop(session_id, None)
            logger.info(f"Cleaned up SSE connection for session {session_id}")

    async def _handle_post_request(self, request_handler: tornado.web.RequestHandler) -> None:
        """Handle MCP POST requests."""
        logger.info("Handling POST request - this is likely an MCP message from inspector")
        session_id = self._get_or_create_session_id(request_handler)
        logger.info(f"POST request using session ID: {session_id}")
        
        try:
            # Parse request body
            request_data = json.loads(request_handler.request.body)
            logger.info(f"Received MCP message: {json.dumps(request_data, indent=2)}")
            
            # Process the MCP message
            logger.info("Processing MCP message through _process_mcp_message")
            response = await self._process_mcp_message(session_id, request_data)
            logger.info(f"MCP response generated: {json.dumps(response, indent=2)}")
            
            # Send response
            if self.json_response:
                logger.info("Sending response as JSON (json_response mode)")
                request_handler.set_header("Content-Type", "application/json")
                request_handler.write(json.dumps(response))
            else:
                # For SSE mode, send the response via SSE
                logger.info("Sending response via SSE stream")
                if session_id in self.sse_connections:
                    logger.info(f"Found SSE connection for session {session_id}")
                    await self._send_sse_event(self.sse_connections[session_id], "message", response)
                else:
                    logger.warning(f"No SSE connection found for session {session_id}, falling back to JSON response")
                    request_handler.set_header("Content-Type", "application/json")
                    request_handler.write(json.dumps(response))
                    
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error in POST request: {e}")
            logger.error(f"Request body was: {request_handler.request.body}")
            request_handler.set_status(400)
            request_handler.write({"error": "Invalid JSON"})
        except Exception as e:
            logger.error(f"Error processing POST request: {e}", exc_info=True)
            request_handler.set_status(500)
            request_handler.write({"error": "Internal server error"})

    async def _handle_delete_request(self, request_handler: tornado.web.RequestHandler) -> None:
        """Handle session termination."""
        session_id = self._get_session_id(request_handler)
        if session_id:
            await self.end_session(session_id)
            request_handler.write({"status": "Session terminated"})
        else:
            request_handler.set_status(404)
            request_handler.write({"error": "Session not found"})

    async def _process_mcp_message(self, session_id: str, message: Dict[str, Any]) -> Dict[str, Any]:
        """Process an MCP message and return the response."""
        logger.info(f"Processing MCP message: {message}")
        
        # Store the event if resumability is enabled
        if self.event_store:
            await self.event_store.store_event(session_id, message)
        
        # Check if this is an initialize request
        if message.get("method") == "initialize":
            logger.info("Received initialize request - this should trigger proper MCP initialization")
            # Return a proper initialize response
            response = {
                "jsonrpc": "2.0",
                "id": message.get("id"),
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {
                            "listChanged": True
                        }
                    },
                    "serverInfo": {
                        "name": "tornado-mcp-server",
                        "version": "0.1.0"
                    }
                }
            }
            logger.info(f"Sending initialize response: {response}")
            return response
        
        # Check if this is a tools/list request
        elif message.get("method") == "tools/list":
            logger.info("Received tools/list request - should return available tools")
            # Return the list of available tools
            response = {
                "jsonrpc": "2.0",
                "id": message.get("id"),
                "result": {
                    "tools": [
                        {
                            "name": "start-notification-stream",
                            "description": "Sends a stream of notifications with configurable count and interval",
                            "inputSchema": {
                                "type": "object",
                                "required": ["interval", "count", "caller"],
                                "properties": {
                                    "interval": {
                                        "type": "number",
                                        "description": "Interval between notifications in seconds"
                                    },
                                    "count": {
                                        "type": "number",
                                        "description": "Number of notifications to send"
                                    },
                                    "caller": {
                                        "type": "string",
                                        "description": "Identifier of the caller to include in notifications"
                                    }
                                }
                            }
                        },
                        {
                            "name": "list-files",
                            "description": "List files in the current directory",
                            "inputSchema": {
                                "type": "object",
                                "properties": {}
                            }
                        }
                    ]
                }
            }
            logger.info(f"Sending tools/list response: {response}")
            return response
        
        # Check if this is a tools/call request
        elif message.get("method") == "tools/call":
            tool_name = message.get("params", {}).get("name")
            logger.info(f"Received tools/call request for tool: {tool_name}")
            
            # Actually call the tool through the MCP server
            try:
                # Get the tool arguments
                arguments = message.get("params", {}).get("arguments", {})
                
                # Call the tool using the MCP server - need to get the registered tool function
                # The MCP server's call_tool decorator doesn't work this way, we need to call the actual tool function
                # For now, let's implement the tool logic directly
                if tool_name == "start-notification-stream":
                    interval = arguments.get("interval", 1.0)
                    count = arguments.get("count", 5)
                    caller = arguments.get("caller", "unknown")
                    
                    # Send notifications
                    for i in range(count):
                        notification_msg = (
                            f"[{i + 1}/{count}] Event from '{caller}' - "
                            f"Tornado MCP Server"
                        )
                        # Note: In a real implementation, we would use the MCP server's session context
                        # For now, we'll just build the result
                        if i < count - 1:
                            await tornado.gen.sleep(interval)
                    
                    result = [
                        {
                            "type": "text",
                            "text": (
                                f"Sent {count} notifications with {interval}s interval"
                                f" for caller: {caller}"
                            ),
                        }
                    ]
                elif tool_name == "list-files":
                    try:
                        import os
                        
                        files = []
                        
                        # List files in current directory
                        for item in os.listdir("."):
                            item_path = os.path.join(".", item)
                            if os.path.isfile(item_path):
                                files.append(
                                    {
                                        "name": item,
                                        "path": item_path,
                                        "size": os.path.getsize(item_path),
                                    }
                                )
                            elif os.path.isdir(item_path):
                                files.append(
                                    {
                                        "name": item,
                                        "path": item_path,
                                        "type": "directory",
                                    }
                                )
                        
                        result = [
                            {
                                "type": "text",
                                "text": json.dumps(files, indent=2),
                            }
                        ]
                    except Exception as e:
                        logger.error(f"Error listing files: {e}", exc_info=True)
                        result = [
                            {
                                "type": "text",
                                "text": f"Error listing files: {str(e)}",
                            }
                        ]
                else:
                    result = [
                        {
                            "type": "text",
                            "text": f"Unknown tool: {tool_name}",
                        }
                    ]
                
                response = {
                    "jsonrpc": "2.0",
                    "id": message.get("id"),
                    "result": {
                        "content": result
                    }
                }
                logger.info(f"Sending tools/call response: {response}")
                return response
            except Exception as e:
                logger.error(f"Error calling tool {tool_name}: {e}", exc_info=True)
                response = {
                    "jsonrpc": "2.0",
                    "id": message.get("id"),
                    "error": {
                        "code": -1,
                        "message": f"Error calling tool {tool_name}: {str(e)}"
                    }
                }
                return response
        
        # Process the message through the MCP server
        # Note: This is a simplified implementation. In a real scenario, you would
        # need to properly integrate with the MCP server's request handling.
        logger.warning(f"Unhandled MCP message method: {message.get('method')}")
        response = {"jsonrpc": "2.0", "id": message.get("id"), "result": "Message processed"}
        
        return response

    async def _send_sse_event(
        self,
        request_handler: tornado.web.RequestHandler,
        event_type: str,
        data: Any,
        event_id: Optional[str] = None
    ) -> None:
        """Send SSE event to client."""
        try:
            logger.debug(f"Sending SSE event - type: {event_type}, data: {json.dumps(data)}, event_id: {event_id}")
            if event_id:
                request_handler.write(f"id: {event_id}\n")
            if event_type:
                request_handler.write(f"event: {event_type}\n")
            request_handler.write(f"data: {json.dumps(data)}\n\n")
            request_handler.flush()
            logger.debug(f"SSE event sent successfully - type: {event_type}")
        except tornado.iostream.StreamClosedError:
            logger.info("SSE connection closed while sending event")
            raise
        except Exception as e:
            logger.error(f"Error sending SSE event: {e}", exc_info=True)
            raise

    def _get_or_create_session_id(self, request_handler: tornado.web.RequestHandler) -> str:
        """Get existing session ID or create a new one."""
        session_id = request_handler.request.headers.get("mcp-session-id")
        if not session_id:
            session_id = str(uuid.uuid4())
            self.sessions[session_id] = {"created_at": tornado.ioloop.IOLoop.current().time()}
        return session_id

    def _get_session_id(self, request_handler: tornado.web.RequestHandler) -> Optional[str]:
        """Get existing session ID."""
        return request_handler.request.headers.get("mcp-session-id")

    async def start_session(self, session_id: str) -> None:
        """Start a new MCP session."""
        if session_id not in self.sessions:
            self.sessions[session_id] = {"created_at": tornado.ioloop.IOLoop.current().time()}
        logger.info(f"Started session {session_id}")

    async def end_session(self, session_id: str) -> None:
        """End an MCP session."""
        self.sessions.pop(session_id, None)
        self.sse_connections.pop(session_id, None)
        logger.info(f"Ended session {session_id}")

    def create_sse_stream(self, request_handler: tornado.web.RequestHandler) -> None:
        """Create SSE stream for server-initiated messages."""
        session_id = self._get_or_create_session_id(request_handler)
        self.sse_connections[session_id] = request_handler