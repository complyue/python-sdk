"""
Jupyter Server plugin for MCP StreamableHTTP server.

This plugin provides a Jupyter Server extension that exposes MCP (Model Context Protocol)
functionality through the StreamableHTTP transport, allowing AI assistants and other tools
to interact with Jupyter environments via HTTP.
"""

from ._version import __version__
from .extension import JupyterMCPPlugin

__all__ = ["__version__", "JupyterMCPPlugin"]


def _jupyter_server_extension_paths():
    """
    Returns the Jupyter server extension paths for this plugin.
    
    This function is automatically discovered by Jupyter Server.
    """
    return [{"module": "jupyter_mcp_plugin.extension", "app": JupyterMCPPlugin}]


# Keep the old function name for backward compatibility
def _jupyter_server_extension_points():
    """
    Returns the Jupyter server extension points for this plugin.
    
    This function is automatically discovered by Jupyter Server.
    Deprecated: Use _jupyter_server_extension_paths instead.
    """
    return _jupyter_server_extension_paths()