"""
Tornado handlers for Jupyter MCP Plugin using native Tornado components.

This module provides Tornado request handlers that use the new Tornado-native
components instead of ASGI conversion.
"""

import json
import logging
from typing import Any, Dict, Optional

import tornado.web

from .tornado_session_manager import TornadoSessionManager

logger = logging.getLogger(__name__)


class MCPHandler(tornado.web.RequestHandler):
    """
    Tornado request handler for MCP requests using native Tornado components.

    This handler processes MCP HTTP requests (POST, GET, DELETE) directly
    without any ASGI conversion layer.
    """

    def initialize(
        self,
        session_manager: TornadoSessionManager,
        serverapp: Optional[Any] = None,
    ):
        """Initialize the handler with required dependencies."""
        self.session_manager = session_manager
        self.serverapp = serverapp

    def check_xsrf_cookie(self):
        # Skip XSRF check for MCP endpoints
        return

    def xsrf_token(self):
        # Override xsrf_token to disable CSRF token generation.
        return None

    async def prepare(self):
        """Called before the request is processed."""
        # Set appropriate headers for CORS
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header(
            "Access-Control-Allow-Headers",
            "Content-Type, Accept, mcp-session-id, mcp-protocol-version, last-event-id",
        )
        self.set_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")

    def options(self, *args, **kwargs):
        """Handle OPTIONS requests for CORS preflight."""
        self.set_status(204)
        self.finish()

    async def get(self, path: str = ""):
        """Handle GET requests for SSE streams."""
        try:
            logger.info(f"Received GET request to: {path}")
            logger.info(f"Headers: {dict(self.request.headers)}")

            # Forward to session manager directly
            await self.session_manager.handle_request(self)
            logger.info("Session manager handled GET request successfully")

        except Exception as e:
            logger.error(f"Error handling MCP GET request: ", exc_info=True)
            self.set_status(500)
            self.write({"error": "Internal server error"})

    async def post(self, path: str = ""):
        """Handle POST requests containing MCP messages."""
        try:
            logger.info(f"POST request received: {path}")
            logger.info(f"Request body: {self.request.body}")

            # Forward to session manager directly
            await self.session_manager.handle_request(self)
            logger.info("Session manager handled POST request successfully")

        except Exception as e:
            logger.error(f"Error handling MCP POST request: ", exc_info=True)
            self.set_status(500)
            self.write({"error": "Internal server error"})

    async def delete(self, path: str = ""):
        """Handle DELETE requests for session termination."""
        try:
            logger.info(f"DELETE request received: {path}")

            # Forward to session manager directly
            await self.session_manager.handle_request(self)
            logger.info("Session manager handled DELETE request successfully")

        except Exception as e:
            logger.error(f"Error handling MCP DELETE request: ", exc_info=True)
            self.set_status(500)
            self.write({"error": "Internal server error"})
