#!/usr/bin/env python3
"""
Standalone Tornado MCP Server.

This is a tornado-only implementation of an MCP (Model Context Protocol) server
using the StreamableHTTP transport, without any Jupyter dependencies.
"""
import sys

import json
import logging
from typing import Any, Dict, Optional

import tornado.web
import tornado.gen
import tornado.ioloop
from mcp.server.lowlevel import Server as MCPServer

from tornado_event_store import TornadoEventStore
from tornado_session_manager import TornadoSessionManager
from handlers import MCPHandler

# Configure logging
logger = logging.getLogger(__name__)


class TornadoMCPServer:
    """
    Standalone Tornado MCP Server.

    This server provides MCP (Model Context Protocol) functionality through
    the StreamableHTTP transport, built on pure Tornado without Jupyter dependencies.
    """

    def __init__(
        self,
        port: int = 8888,
        mcp_path: str = "/mcp",
        json_response: bool = False,
        enable_resumability: bool = True,
        max_events_per_stream: int = 100,
    ):
        """Initialize the Tornado MCP Server."""
        self.port = port
        self.mcp_path = mcp_path
        self.json_response = json_response
        self.enable_resumability = enable_resumability
        self.max_events_per_stream = max_events_per_stream

        logger.info(f"Initializing Tornado MCP Server with path: {self.mcp_path}")
        logger.info(f"JSON response mode: {self.json_response}")
        logger.info(f"Resumability enabled: {self.enable_resumability}")

        # Initialize MCP server
        self.mcp_server = MCPServer("tornado-mcp-server")

        # Register MCP tools
        self._register_tools()

        # Initialize event store for resumability
        self.event_store = (
            TornadoEventStore(max_events_per_stream=self.max_events_per_stream)
            if self.enable_resumability
            else None
        )

        # Initialize session manager
        self.session_manager = TornadoSessionManager(
            mcp_server=self.mcp_server,
            event_store=self.event_store,
            json_response=self.json_response,
        )

        # Start the session manager
        self._session_manager_task = None

        # Initialize Tornado application
        self.app = self._create_tornado_app()

    def _register_tools(self):
        """Register MCP tools with the server."""

        @self.mcp_server.call_tool()
        async def call_tool(name: str, arguments: dict) -> list:
            """Handle tool calls."""
            ctx = self.mcp_server.request_context

            if name == "start-notification-stream":
                interval = arguments.get("interval", 1.0)
                count = arguments.get("count", 5)
                caller = arguments.get("caller", "unknown")

                # Send notifications
                for i in range(count):
                    notification_msg = (
                        f"[{i + 1}/{count}] Event from '{caller}' - "
                        f"Tornado MCP Server"
                    )
                    await ctx.session.send_log_message(
                        level="info",
                        data=notification_msg,
                        logger="notification_stream",
                        related_request_id=ctx.request_id,
                    )
                    logger.debug(
                        f"Sent notification {i + 1}/{count} for caller: {caller}"
                    )
                    if i < count - 1:
                        await tornado.gen.sleep(interval)

                return [
                    {
                        "type": "text",
                        "text": (
                            f"Sent {count} notifications with {interval}s interval"
                            f" for caller: {caller}"
                        ),
                    }
                ]

            elif name == "list-files":
                """List files in the current directory."""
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

                    return [
                        {
                            "type": "text",
                            "text": json.dumps(files, indent=2),
                        }
                    ]
                except Exception as e:
                    logger.error(f"Error listing files: ", exc_info=True)
                    return [
                        {
                            "type": "text",
                            "text": f"Error listing files: {str(e)}",
                        }
                    ]

            else:
                return [
                    {
                        "type": "text",
                        "text": f"Unknown tool: {name}",
                    }
                ]

        @self.mcp_server.list_tools()
        async def list_tools() -> list:
            """List available tools."""
            return [
                {
                    "name": "start-notification-stream",
                    "description": (
                        "Sends a stream of notifications with configurable count"
                        " and interval"
                    ),
                    "inputSchema": {
                        "type": "object",
                        "required": ["interval", "count", "caller"],
                        "properties": {
                            "interval": {
                                "type": "number",
                                "description": "Interval between notifications in seconds",
                            },
                            "count": {
                                "type": "number",
                                "description": "Number of notifications to send",
                            },
                            "caller": {
                                "type": "string",
                                "description": (
                                    "Identifier of the caller to include in notifications"
                                ),
                            },
                        },
                    },
                },
                {
                    "name": "list-files",
                    "description": "List files in the current directory",
                    "inputSchema": {
                        "type": "object",
                        "properties": {},
                    },
                },
            ]

    async def _start_session_manager(self):
        """Start the session manager in the event loop."""
        logger.info("Tornado MCP Server session manager started")

    def _create_tornado_app(self) -> tornado.web.Application:
        """Create the Tornado web application."""
        return tornado.web.Application(
            [
                (
                    rf"{self.mcp_path}(.*)",
                    MCPHandler,
                    {
                        "session_manager": self.session_manager,
                    },
                ),
            ],
            debug=True,
        )

    def start(self):
        """Start the Tornado server."""
        logger.info(f"Starting Tornado MCP Server on port {self.port}")
        logger.info(
            f"MCP endpoint will be at: http://localhost:{self.port}{self.mcp_path}"
        )

        # Start the session manager
        tornado.ioloop.IOLoop.current().run_sync(self._start_session_manager)

        self.app.listen(self.port)

        # Start the Tornado IOLoop
        tornado.ioloop.IOLoop.current().start()

    def shutdown(self):
        """Shutdown the server gracefully."""
        logger.info("Shutting down Tornado MCP Server")

        # Terminate the session manager
        if hasattr(self, "session_manager"):
            # The session manager will be cleaned up automatically
            pass


def main():
    """Main entry point for the server."""
    import argparse

    parser = argparse.ArgumentParser(description="Tornado MCP Server")
    parser.add_argument("--port", type=int, default=8888, help="Port to listen on")
    parser.add_argument(
        "--mcp-path", type=str, default="/mcp", help="URL path for MCP endpoints"
    )
    parser.add_argument(
        "--json-response",
        action="store_true",
        help="Use JSON responses instead of SSE streams",
    )
    parser.add_argument(
        "--no-resumability", action="store_true", help="Disable connection resumability"
    )
    parser.add_argument(
        "--max-events", type=int, default=100, help="Maximum events to store per stream"
    )

    args = parser.parse_args()

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # Create and start the server
    server = TornadoMCPServer(
        port=args.port,
        mcp_path=args.mcp_path,
        json_response=args.json_response,
        enable_resumability=not args.no_resumability,
        max_events_per_stream=args.max_events,
    )

    # Run the server
    server.start()


if __name__ == "__main__":
    main()
