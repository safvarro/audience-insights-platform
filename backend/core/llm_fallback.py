"""
LLM fallback helpers.

Used to route Anthropic failures to an OpenAI fallback provider while keeping
call-site code small and consistent.
"""

from __future__ import annotations

import logging
from typing import Awaitable, Callable, Optional, TypeVar

T = TypeVar("T")

logger = logging.getLogger(__name__)


def _truncate(s: str, n: int = 300) -> str:
    s = s or ""
    return s if len(s) <= n else (s[: n - 3] + "...")


async def with_fallback_async(
    *,
    primary: Callable[[], Awaitable[T]],
    fallback: Callable[[], Awaitable[T]],
    label: str,
    primary_name: str,
    fallback_name: str,
    on_primary_error_log_level: int = logging.WARNING,
) -> T:
    """Run `primary`; on any exception run `fallback`."""
    try:
        return await primary()
    except Exception as e:
        logger.log(
            on_primary_error_log_level,
            "llm_fallback async: primary failed; invoking fallback | label=%s primary=%s fallback=%s err=%s",
            label,
            primary_name,
            fallback_name,
            f"{type(e).__name__}: {_truncate(str(e))}",
        )
        return await fallback()


def with_fallback_sync(
    *,
    primary: Callable[[], T],
    fallback: Callable[[], T],
    label: str,
    primary_name: str,
    fallback_name: str,
    on_primary_error_log_level: int = logging.WARNING,
) -> T:
    """Run `primary`; on any exception run `fallback`."""
    try:
        return primary()
    except Exception as e:
        logger.log(
            on_primary_error_log_level,
            "llm_fallback sync: primary failed; invoking fallback | label=%s primary=%s fallback=%s err=%s",
            label,
            primary_name,
            fallback_name,
            f"{type(e).__name__}: {_truncate(str(e))}",
        )
        return fallback()

