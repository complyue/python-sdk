"""
Jupyter Server extension for MCP StreamableHTTP server.

This extension provides a Jupyter Server plugin that exposes MCP (Model Context Protocol)
functionality through the StreamableHTTP transport, allowing AI assistants and other tools
to interact with Jupyter environments via HTTP.
"""

import json
import logging
from typing import Any, Dict, Optional

import tornado.web
import tornado.gen
import tornado.ioloop
from jupyter_server.base.handlers import APIHandler
from jupyter_server.extension.application import ExtensionApp
from mcp.server.lowlevel import Server as MCPServer

from .tornado_event_store import TornadoEventStore
from .tornado_session_manager import TornadoSessionManager
from .handlers import MCPHandler


def _jupyter_server_extension_points():
    """
    Returns the extension points for Jupyter Server.

    This function is required by Jupyter Server to discover and load the extension.
    """
    return [
        {
            "module": "jupyter_mcp_plugin.extension",
            "app": JupyterMCPPlugin,
        }
    ]


def _jupyter_server_extension_paths():
    """
    Returns the extension paths for Jupyter Server (legacy function).

    This function is for backward compatibility with older versions of Jupyter Server.
    """
    return _jupyter_server_extension_points()


# Configure logging
logger = logging.getLogger(__name__)


class JupyterMCPPlugin(ExtensionApp):
    """
    Jupyter Server extension for MCP StreamableHTTP server.

    This extension provides MCP (Model Context Protocol) functionality through
    the StreamableHTTP transport, integrated with Jupyter Server's Tornado web framework.
    """

    name = "jupyter_mcp_plugin"
    app_name = "Jupyter MCP Plugin"
    description = "MCP StreamableHTTP server for Jupyter"

    # Configuration options
    mcp_path = "/mcp"
    json_response = False
    enable_resumability = True
    max_events_per_stream = 100

    def initialize_settings(self):
        """Initialize the extension settings."""
        super().initialize_settings()

        # Get configuration from jupyter_server_config.py
        if self.serverapp:
            config = self.serverapp.config.get(self.name, {})
            self.mcp_path = config.get("mcp_path", self.mcp_path)
            self.json_response = config.get("json_response", self.json_response)
            self.enable_resumability = config.get(
                "enable_resumability", self.enable_resumability
            )
            self.max_events_per_stream = config.get(
                "max_events_per_stream", self.max_events_per_stream
            )

        logger.info(f"Initializing Jupyter MCP Plugin with path: {self.mcp_path}")
        logger.info(f"JSON response mode: {self.json_response}")
        logger.info(f"Resumability enabled: {self.enable_resumability}")

        # Initialize MCP server
        self.mcp_server = MCPServer("jupyter-mcp-server")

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
                        f"Jupyter MCP Plugin"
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

            elif name == "list-notebooks":
                """List available notebooks in the Jupyter environment."""
                try:
                    contents_manager = self.serverapp.contents_manager
                    notebooks = []

                    # Get notebooks from the root directory
                    for item in contents_manager.get("/").get("content", []):
                        if item.get("type") == "notebook":
                            notebooks.append(
                                {
                                    "name": item["name"],
                                    "path": item["path"],
                                    "last_modified": item.get("last_modified"),
                                }
                            )

                    return [
                        {
                            "type": "text",
                            "text": json.dumps(notebooks, indent=2, default=str),
                        }
                    ]
                except Exception as e:
                    logger.error(f"Error listing notebooks: ", exc_info=True)
                    return [
                        {
                            "type": "text",
                            "text": f"Error listing notebooks: {str(e)}",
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
                    "name": "list-notebooks",
                    "description": "List available notebooks in the Jupyter environment",
                    "inputSchema": {
                        "type": "object",
                        "properties": {},
                    },
                },
            ]

    def _start_session_manager(self):
        """Start the session manager in the event loop."""
        # The TornadoSessionManager doesn't need to be started like the ASGI one
        # It's ready to handle requests immediately
        logger.info("Jupyter MCP Plugin session manager initialized")

    def initialize_handlers(self):
        """Initialize the HTTP handlers for the extension."""
        super().initialize_handlers()

        # Add MCP handler
        self.handlers.append(
            (
                rf"{self.mcp_path}(.*)",
                MCPHandler,
                {
                    "session_manager": self.session_manager,
                    "serverapp": self.serverapp,
                },
            )
        )

        logger.info(f"MCP handler registered at: {self.mcp_path}")

    def shutdown(self):
        """Clean up resources when the extension is shut down."""
        logger.info("Shutting down Jupyter MCP Plugin")

        # The TornadoSessionManager doesn't have a separate task to cancel
        # It will be cleaned up automatically when the extension is shut down
        if hasattr(self, "session_manager"):
            # Clean up any active sessions
            for session_id in list(self.session_manager.sessions.keys()):
                tornado.ioloop.IOLoop.current().spawn_callback(
                    self.session_manager.end_session, session_id
                )

        super().shutdown()
