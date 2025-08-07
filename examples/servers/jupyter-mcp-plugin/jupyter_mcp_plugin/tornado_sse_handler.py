"""
Tornado-native SSE handler for Jupyter MCP Plugin.

This module provides a Tornado-native implementation of Server-Sent Events
without any ASGI dependencies.
"""

import json
import logging
from typing import Any, Optional

import tornado.web
import tornado.gen

logger = logging.getLogger(__name__)


class TornadoSSEHandler:
    """
    Tornado-native SSE handler for Jupyter MCP Plugin.
    
    This class implements Server-Sent Events using Tornado's native capabilities,
    providing proper SSE formatting and connection management.
    """

    def __init__(self, request_handler: tornado.web.RequestHandler):
        """Initialize SSE handler."""
        self.request_handler = request_handler
        self.is_closed = False

    async def send_event(
        self, 
        event_type: str, 
        data: Any, 
        event_id: Optional[str] = None
    ) -> None:
        """Send SSE event to client."""
        if self.is_closed:
            logger.warning("Attempted to send event to closed SSE connection")
            return

        try:
            # Set SSE headers if not already set
            self._ensure_sse_headers()
            
            # Format and send the SSE event
            if event_id:
                self.request_handler.write(f"id: {event_id}\n")
            if event_type:
                self.request_handler.write(f"event: {event_type}\n")
            
            # Serialize data to JSON and send
            json_data = json.dumps(data)
            self.request_handler.write(f"data: {json_data}\n\n")
            self.request_handler.flush()
            
            logger.debug(f"Sent SSE event: type={event_type}, id={event_id}")
            
        except tornado.iostream.StreamClosedError:
            logger.info("SSE connection closed while sending event")
            self.close()
        except Exception as e:
            logger.error(f"Error sending SSE event: ", exc_info=True)
            self.close()

    async def send_heartbeat(self) -> None:
        """Send heartbeat to keep connection alive."""
        if self.is_closed:
            return
            
        try:
            self._ensure_sse_headers()
            self.request_handler.write(": heartbeat\n\n")
            self.request_handler.flush()
            logger.debug("Sent SSE heartbeat")
        except tornado.iostream.StreamClosedError:
            logger.info("SSE connection closed during heartbeat")
            self.close()
        except Exception as e:
            logger.error(f"Error sending SSE heartbeat: ", exc_info=True)
            self.close()

    def close(self) -> None:
        """Close SSE connection."""
        if not self.is_closed:
            self.is_closed = True
            try:
                self.request_handler.finish()
            except Exception:
                # Ignore errors when closing
                pass
            logger.debug("SSE connection closed")

    def _ensure_sse_headers(self) -> None:
        """Ensure proper SSE headers are set."""
        headers = self.request_handler._headers
        
        if "Content-Type" not in headers:
            self.request_handler.set_header("Content-Type", "text/event-stream")
        if "Cache-Control" not in headers:
            self.request_handler.set_header("Cache-Control", "no-cache")
        if "Connection" not in headers:
            self.request_handler.set_header("Connection", "keep-alive")
        if "Access-Control-Allow-Origin" not in headers:
            self.request_handler.set_header("Access-Control-Allow-Origin", "*")

    async def start_heartbeat_loop(self, interval: float = 30.0) -> None:
        """Start a loop to send periodic heartbeats."""
        while not self.is_closed:
            try:
                await tornado.gen.sleep(interval)
                if not self.is_closed:
                    await self.send_heartbeat()
            except Exception as e:
                logger.error(f"Error in heartbeat loop: ", exc_info=True)
                break

    def is_connection_closed(self) -> bool:
        """Check if the connection is closed."""
        return self.is_closed or self.request_handler._finished