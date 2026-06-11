"""
External MCP Tool Loader for the Audience AI chat agent.

This module owns everything related to the External Data MCP integration:
  - Server connection config (env-driven, with safe defaults)
  - Async helper to fetch tools (cached + lock-protected; fetched once per process)
  - Sync convenience wrapper for non-async init paths
  - Backward-compatible async context manager for notebooks / tests

NOTE: langchain-mcp-adapters >=0.1.0 removed context-manager support.
The correct API is:
    client = MultiServerMCPClient(config)
    tools  = await client.get_tools()
"""

from __future__ import annotations

import asyncio
import base64
import logging
import os
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, List, Optional

logger = logging.getLogger(__name__)

_tools_cache: Optional[List[Any]] = None
_tools_lock = asyncio.Lock()


def _load_dotenv_if_present() -> None:
    """Load `.env` into process env (best-effort, no-op if unavailable)."""
    try:
        from pathlib import Path

        from dotenv import load_dotenv

        # Do not override real environment variables.
        load_dotenv(dotenv_path=Path.cwd() / ".env", override=False)
    except Exception:
        return


def _get_external_config() -> dict:
    """Build the MultiServerMCPClient config dict, reading env vars at call time."""
    _load_dotenv_if_present()

    api_key = os.getenv(
        "EXTERNAL_API_KEY",
        "",
    )
    if not api_key:
        logger.warning("EXTERNAL_API_KEY is not set — External MCP tools will be unavailable")

    # Allow overriding the endpoint (some repos use EXTERNAL_API_URL in .env).
    url =  "https://api.externaldata.xyz/v2/mcp"

    headers: dict[str, str] = {}
    if api_key:
        # Allow explicit override (e.g., "Basic" vs "Bearer").
        scheme = (os.getenv("EXTERNAL_AUTH_SCHEME", "") or "").strip()

        # If the user already provided a full Authorization value, respect it.
        # e.g. EXTERNAL_API_KEY="Bearer ...", or "Basic ...".
        if api_key.lower().startswith(("bearer ", "basic ")):
            headers["Authorization"] = api_key
        else:
            # Heuristic: some External keys are base64 of "id:secret" (Basic auth).
            if not scheme:
                try:
                    # External keys are often URL-safe base64. Decode best-effort and
                    # detect "id:secret" style credentials.
                    padded = api_key + "=" * ((4 - (len(api_key) % 4)) % 4)
                    decoded = base64.b64decode(padded, altchars=b"-_", validate=False)
                    if b":" in decoded:
                        scheme = "Basic"
                except Exception:
                    scheme = "Bearer"

            headers["Authorization"] = f"{scheme} {api_key}"

    return {
        "external": {
            "url": url,
            "transport": "streamable_http",
            "headers": headers,
        }
    }


async def get_external_tools(*, refresh: bool = False) -> List[Any]:
    """
    Connect to the External MCP server and return all available LangChain tools.

    Results are cached for the lifetime of the process so the MCP server is
    hit exactly once, unless `refresh=True` is passed.

    Returns an empty list if the connection fails (non-fatal).
    """
    global _tools_cache

    if _tools_cache is not None and not refresh:
        return _tools_cache

    async with _tools_lock:
        if _tools_cache is not None and not refresh:
            return _tools_cache

        import traceback

        try:
            from langchain_mcp_adapters.client import MultiServerMCPClient

            config = _get_external_config()

            api_key = os.getenv("EXTERNAL_API_KEY", "")
            external_url = config["external"]["url"]
            key_preview = (
                f"{api_key[:8]}...{api_key[-4:]}"
                if len(api_key) > 12
                else f"({len(api_key)} chars)"
            )
            logger.info("Connecting to External MCP: %s  key=%s", external_url, key_preview)

            client = MultiServerMCPClient(config)
            tools = await client.get_tools()

            try:
                tool_names = [getattr(t, "name", type(t).__name__) for t in tools]
                print(f"[external_mcp] Loaded {len(tools)} External tool(s): {tool_names}")
            except Exception:
                print(f"[external_mcp] Loaded {len(tools)} External tool(s).")

            logger.info(
                "External MCP connected — %d tool(s) loaded: %s",
                len(tools),
                [getattr(t, "name", type(t).__name__) for t in tools],
            )

            _tools_cache = tools
            return tools

        except ImportError:
            logger.error(
                "langchain-mcp-adapters is not installed. "
                "Add it to dependencies (pip install langchain-mcp-adapters)."
            )
            _tools_cache = []
            return []
        except Exception:
            logger.error("External MCP connection failed:\n%s", traceback.format_exc())
            _tools_cache = []
            return []


def get_external_tools_sync(*, refresh: bool = False) -> List[Any]:
    """
    Synchronous wrapper for environments that need tools at import/startup time.

    If called while an event loop is already running, returns the cached
    tool list (or an empty list) rather than trying to nest event loops.
    """
    try:
        asyncio.get_running_loop()
        return _tools_cache or []
    except RuntimeError:
        return asyncio.run(get_external_tools(refresh=refresh))


@asynccontextmanager
async def external_mcp_lifespan() -> AsyncIterator[List[Any]]:
    """Async context manager that fetches External MCP tools and yields them."""
    tools = await get_external_tools()
    yield tools
