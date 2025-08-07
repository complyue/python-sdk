#!/usr/bin/env python3
"""
Script to start Jupyter Server with the MCP Plugin loaded directly.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from jupyter_server.serverapp import ServerApp
from jupyter_mcp_plugin.extension import JupyterMCPPlugin

def main():
    print("Starting Jupyter Server with MCP Plugin...")
    print("Server will be available at: http://localhost:8888")
    print("MCP endpoint will be at: http://localhost:8888/mcp")
    print("Press Ctrl+C to stop the server")
    
    try:
        # Create and configure the server app
        app = ServerApp()
        app.port = 8888
        app.open_browser = False
        app.ip = "localhost"
        app.allow_root = True
        app.token = ""
        app.password = ""
        
        # Initialize our extension
        extension = JupyterMCPPlugin()
        extension.initialize(app)
        
        # Start the server
        app.start()
    except KeyboardInterrupt:
        print("\nShutting down server...")

if __name__ == "__main__":
    main()