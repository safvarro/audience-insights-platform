"""Backward-compatible shim — real implementation lives in external_mcp.py."""
from src.react_agent.external_mcp import (  # noqa: F401
    get_external_tools,
    get_external_tools_sync,
    external_mcp_lifespan,
)
