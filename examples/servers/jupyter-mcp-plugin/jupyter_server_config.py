"""
Jupyter Server configuration for the MCP Plugin.

This is an example configuration file that shows how to enable and configure
the Jupyter MCP Plugin.
"""

# Import our extension directly
from jupyter_mcp_plugin.extension import JupyterMCPPlugin

# Load the extension manually
def load_jupyter_mcp_extension(server_app):
    """Load the Jupyter MCP Plugin extension."""
    extension = JupyterMCPPlugin()
    extension.initialize(server_app)
    return extension

# Enable the Jupyter MCP Plugin
c.ServerApp.jpserver_extensions = {
    "jupyter_mcp_plugin": True,
}

# Configure the MCP Plugin
c.JupyterMCPPlugin.mcp_path = "/mcp"

# Use JSON responses instead of SSE streams
c.JupyterMCPPlugin.json_response = False

# Enable connection resumability
c.JupyterMCPPlugin.enable_resumability = True

# Maximum events to store per stream
c.JupyterMCPPlugin.max_events_per_stream = 100

# Optional: Configure logging
import logging
logging.getLogger("jupyter_mcp_plugin").setLevel(logging.INFO)