"""In-memory TTL token cache for masking External S3 presigned URLs.

The agent receives real External / S3 presigned URLs from the MCP server but we do not
want those URLs to appear in the chat. Instead we issue a short opaque token that
maps to the real URL, embed the token in a branded-looking markdown link, and let
our own backend do a 307 redirect when the user clicks through.

Design choices
--------------
* **In-memory only** — presigned URLs already expire in ~1 hour, so durability
  across restarts is pointless. If the server restarts the user simply asks for
  the audience again.
* **Dedup on original URL** — if the same URL is masked twice inside the TTL we
  reuse the same token. Keeps the chat history stable if the agent echoes a URL.
* **Expiry is lazy + swept** — every `resolve()` call drops stale entries for
  the token it touches, and the main app wires `purge_expired()` into its
  existing 5-minute cleanup loop so idle tokens eventually disappear.
"""

from __future__ import annotations

import secrets
import threading
import time
from typing import Dict, Optional, Tuple

# Default TTL matches External's presigned URL lifetime (1 hour). Keep slightly under
# that so we never hand out a live token that maps to an already-expired S3 URL.
_DEFAULT_TTL_SECONDS = 55 * 60  # 55 minutes

_TOKEN_BYTES = 8  # → ~11 URL-safe chars, plenty of entropy for a 1h window

# token -> (url, expires_at_epoch)
_store: Dict[str, Tuple[str, float]] = {}
# url  -> token  (reverse index for dedup)
_url_to_token: Dict[str, str] = {}
_lock = threading.Lock()


def _now() -> float:
    return time.time()


def mask(url: str, ttl_seconds: int = _DEFAULT_TTL_SECONDS) -> str:
    """Store `url` and return a short token mapped to it.

    If `url` is already masked and the existing token is still live, the same
    token is returned (dedup). Otherwise a fresh token is minted.
    """
    if not url:
        raise ValueError("mask() requires a non-empty url")

    now = _now()
    with _lock:
        # Dedup: live token for the same URL → reuse.
        existing = _url_to_token.get(url)
        if existing is not None:
            entry = _store.get(existing)
            if entry and entry[1] > now:
                return existing
            # Stale — drop it and mint a new one below.
            _store.pop(existing, None)
            _url_to_token.pop(url, None)

        # Mint a fresh token, retry on the astronomically unlikely collision.
        for _ in range(5):
            token = secrets.token_urlsafe(_TOKEN_BYTES)
            if token not in _store:
                break
        else:  # pragma: no cover — collision after 5 tries is effectively impossible
            token = secrets.token_urlsafe(_TOKEN_BYTES + 2)

        _store[token] = (url, now + float(ttl_seconds))
        _url_to_token[url] = token
        return token


def resolve(token: str) -> Optional[str]:
    """Return the URL for `token` if it's still live, else None.

    Lazily evicts the entry if expired.
    """
    if not token:
        return None
    now = _now()
    with _lock:
        entry = _store.get(token)
        if not entry:
            return None
        url, exp = entry
        if exp <= now:
            _store.pop(token, None)
            _url_to_token.pop(url, None)
            return None
        return url


def purge_expired() -> int:
    """Drop all expired entries. Returns number evicted. Safe to call often."""
    now = _now()
    removed = 0
    with _lock:
        dead_tokens = [t for t, (_u, exp) in _store.items() if exp <= now]
        for t in dead_tokens:
            url, _exp = _store.pop(t)
            _url_to_token.pop(url, None)
            removed += 1
    return removed


def size() -> int:
    """Current number of live tokens (for diagnostics / tests)."""
    with _lock:
        return len(_store)
