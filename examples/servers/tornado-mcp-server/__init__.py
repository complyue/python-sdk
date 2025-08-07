"""
Tornado MCP Server.

A standalone Tornado-based MCP (Model Context Protocol) server using the StreamableHTTP transport,
without any Jupyter dependencies.
"""

from .server import TornadoMCPServer

__version__ = "0.1.0"
__all__ = ["TornadoMCPServer"]