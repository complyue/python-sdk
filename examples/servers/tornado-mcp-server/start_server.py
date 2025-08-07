#!/usr/bin/env python3
"""
Script to start the standalone Tornado MCP Server.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from server import main

if __name__ == "__main__":
    main()