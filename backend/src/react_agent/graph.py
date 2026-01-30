"""Audience AI Agent graph — database tools + External MCP runtime merge.

    - Async `call_model` / `call_tools` so we can merge MCP tools at runtime.
    - `ToolNode(..., handle_tool_errors=...)` so raw tool exceptions never leak to chat.
    - HTTPS-only sanitizer on outgoing message history (Anthropic rejects non-HTTPS).
    - 32-char cluster_hash stripper on AI replies (user-facing only; never on tool calls).
    - `create_graph_with_persistence(database_url)` signature unchanged, so `main.py`
      Postgres checkpointing keeps working exactly as before.
"""

import logging
import os
import re
import textwrap
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, cast

# Fallback LLM used when the primary model raises any exception.
# Must be reachable via load_chat_model (provider/model format, e.g. "openai/gpt-4o").
FALLBACK_MODEL = os.getenv("OPENAI_FALLBACK_MODEL", "openai/gpt-4.1-mini")

# _TOOL_COMPRESS_* constants control history compression for large ToolMessages.
# IMPORTANT: with GPT-5.4's larger context window we keep MORE recent context
# verbatim and compress older messages much less aggressively. The previous
# 100/100/200 settings truncated trait_search payloads (~7K chars) to ~284
# chars on the same turn the model needed them, causing empty replies.

TOOL_COMPRESS_KEEP_LAST_N = 20     # Last N messages are NEVER compressed (full current context).
TOOL_COMPRESS_HEAD = 2000          # Chars to keep from the start of an older ToolMessage.
TOOL_COMPRESS_TAIL = 1500          # Chars to keep from the end of an older ToolMessage.
TOOL_COMPRESS_MIN_LEN = 6000       # Only compress old ToolMessages above this size.

from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph
from langgraph.prebuilt import ToolNode

from src.react_agent import url_masker
from src.react_agent.configuration import Configuration
from src.react_agent.state import InputState, State
from src.react_agent.tools import TOOLS, get_all_agent_tools
from src.react_agent.utils import load_chat_model
from core.llm_fallback import with_fallback_async
from core.config import LLM_MAX_OUTPUT_TOKENS, LLM_MAX_INPUT_CHARS
from core.markdown_tables import repair_glued_gfm_tables

logger = logging.getLogger(__name__)

# ── Friendly fallbacks shown to users instead of raw errors / tracebacks ──────
_FRIENDLY_TOOL_NODE_ERROR = (
    "The lookup did not complete. Try adjusting your request with more specific "
    "inputs, narrower filters, or a different phrasing, and I can try again."
)


def _tool_error_handler(exc: Exception) -> str:
    """Route tool errors back to either the model (recoverable) or the user.

    ``ToolNode(handle_tool_errors=...)`` accepts a callable that receives the
    raised exception and returns the string put into the ToolMessage that goes
    back into the graph. Two error classes have very different correct
    behaviour:

    1. **Argument-shape errors** (``ToolInvocationError`` wrapping a
       ``pydantic.ValidationError``). The exception's own message names the
       missing/invalid field — e.g. ``trait_hashes: Field required`` for a
       ``generate_icp`` call that omitted the hash list. This is fully
       recoverable: if we hand the validator output back to the model, it
       can re-invoke the SAME tool with the missing field on the next step.
       Replacing this with a generic "lookup did not complete" string strips
       the only piece of feedback the model can act on, and the loop stalls.

    2. **Runtime errors inside the tool body** (network failure, upstream
       500, MCP timeout, etc.). These are not actionable by the model on
       the next turn and would expose stack traces to users — so we keep
       the existing friendly fallback for these.

    Either way we emit a ``logger.exception`` with the full Python
    traceback for server-side diagnosis.
    """
    logger.exception(
        "[ToolNode] tool execution failed exc_type=%s exc=%s",
        type(exc).__name__,
        exc,
    )

    # Detect "the model called the tool with the wrong shape of arguments"
    # vs. "the tool body itself failed". LangGraph wraps Pydantic validation
    # errors in ToolInvocationError; older versions / direct callers may
    # surface ValidationError directly.
    try:
        from langgraph.prebuilt.tool_node import ToolInvocationError  # type: ignore
    except Exception:  # pragma: no cover - import guard
        ToolInvocationError = ()  # type: ignore[assignment]

    try:
        from pydantic import ValidationError  # type: ignore
    except Exception:  # pragma: no cover
        ValidationError = ()  # type: ignore[assignment]

    cause = getattr(exc, "__cause__", None)
    is_arg_error = (
        (ToolInvocationError and isinstance(exc, ToolInvocationError))
        or (ValidationError and isinstance(exc, ValidationError))
        or (ValidationError and cause is not None and isinstance(cause, ValidationError))
    )

    if is_arg_error:
        # Pass the validator's own message back to the model so it can fix
        # the next tool call. Cap length so we don't echo a giant kwargs
        # blob into the next prompt.
        msg = str(exc).strip()
        if len(msg) > 1200:
            msg = msg[:1200] + "...[truncated]"
        return (
            "Tool argument validation failed. Re-invoke the SAME tool on the "
            "next step with the missing or invalid fields corrected — do NOT "
            "fall back to a different tool, do not ask the user, and do not "
            "run new searches. The required data is already in this thread.\n"
            "Validator output:\n" + msg
        )

    # Genuine runtime/body failure — keep the user-friendly canned message.
    return _FRIENDLY_TOOL_NODE_ERROR


_FRIENDLY_MODEL_ERROR_REPLY = (
    "I had a momentary issue finishing that. Please try again in a few seconds, "
    "or shorten your request — I will pick up from there."
)

# Strip 32-hex cluster_hash tokens from AI replies. Tool JSON (personas[*].expressions)
# contains these and the model will otherwise repeat them verbatim, which is meaningless
# to end users.
_HEX32_RE = re.compile(r"\b[a-f0-9]{32}\b", flags=re.IGNORECASE)

# Matches External's S3 presigned URLs, e.g.:
#   https://external-agentic-uploads-experimental.s3.us-east-2.amazonaws.com/<key>?X-Amz-...
# The terminal char class stops at whitespace or common markdown delimiters so the
# query string is captured in full without swallowing trailing punctuation.
_EXTERNAL_S3_RE = re.compile(
    r"https://external-agentic-uploads[\w\-]*\.s3[\w\-.]*\.amazonaws\.com/[^\s\"'<>)\]]+",
    flags=re.IGNORECASE,
)


def _normalize_markdown_reply(text: Any) -> Any:
    """Normalize common formatting mistakes for user-facing replies.

    Defensive layer behind the GPT-5.4-style ``<markdown_subset>`` contract in
    ``prompts.py``. Each rewrite is logged with a counter so we can monitor
    whether the prompt has eliminated the underlying drift and retire the
    regex band-aid.
    """
    if not isinstance(text, str) or not text:
        return text

    s = text
    fired: list[str] = []

    # Strip heading hashes at line starts (forbidden by <markdown_subset>).
    s, n = re.subn(r"(?m)^#{1,6}\s+", "", s)
    if n:
        fired.append(f"strip_atx×{n}")

    # 1) Split inline bullets after a colon.
    # Example: "under: - Domain: intent" → "under:\n- Domain: intent"
    s, n = re.subn(r":\s+-\s+", ":\n- ", s)
    if n:
        fired.append(f"colon_bullet×{n}")

    # 2) If we have something like "under:\n- Domain: ..." but the bullet is not
    # at line start (e.g. "under:\n  - Domain"), normalize indentation.
    s, n = re.subn(r"\n\s+-\s+", "\n- ", s)
    if n:
        fired.append(f"unindent_bullet×{n}")

    # 3) Ensure a blank line before the first bullet list when it immediately
    # follows non-empty text.
    s, n = re.subn(r"([^\n])\n- ", r"\1\n\n- ", s)
    if n:
        fired.append(f"blankline_before_bullets×{n}")

    if fired:
        logger.info("_normalize_markdown_reply: %s", " ".join(fired))

    s = repair_glued_gfm_tables(s)
    return s

# Display host shown to the user. Purely cosmetic — the <a> href always points at
# our own backend (`<base_url>/api/dl/<token>`), never at audience.ai itself.
_BRAND_DISPLAY_HOST = "audience.ai/exports"

# Allowed filename extensions we'll try to echo in the masked display label, in
# order of preference. Anything else (or no extension) falls back to ".csv".
_KNOWN_EXTS = (".csv", ".zip", ".json", ".xlsx", ".tsv", ".parquet")



# Track previously-logged tool-list signatures so we don't spam the same
# tool-name list on every chat turn — only re-log when the merged set changes.
_LOGGED_RUNTIME_TOOL_SIGS: set = set()


async def _get_runtime_tools() -> List[Any]:
    """Best-effort tool list: local TOOLS + External MCP tools (merged at runtime)."""
    try:
        tools = await get_all_agent_tools()
    except Exception:
        logger.exception("_get_runtime_tools: fell back to local TOOLS only")
        tools = list(TOOLS)

    try:
        names = [getattr(t, "name", type(t).__name__) for t in tools]
        sig = tuple(sorted(names))
        if sig not in _LOGGED_RUNTIME_TOOL_SIGS:
            _LOGGED_RUNTIME_TOOL_SIGS.add(sig)
            logger.info(
                "_get_runtime_tools: %d tools available -> %s",
                len(names), names,
            )
            # Also print to stdout so this is visible even if a log handler
            # is filtering this logger (mirrors the pattern in external_mcp.py).
            print(f"[graph] runtime tools ({len(names)}): {names}", flush=True)
        else:
            logger.debug(
                "_get_runtime_tools: %d tools (cached signature)", len(names)
            )
    except Exception:
        logger.exception("_get_runtime_tools: tool-name logging failed (non-fatal)")

    return tools


# ── Content helpers ──────────────────────────────────────────────────────────
def _strip_cluster_hashes(content: Any) -> Any:
    """Remove 32-char hex cluster_hash tokens from user-facing text content."""
    if isinstance(content, str):
        s = _HEX32_RE.sub("", content)
        # Collapse spaces/tabs only — never join newlines into spaces (breaks GFM pipe tables).
        s = re.sub(r"[ \t]+", " ", s)
        s = re.sub(r"\n{3,}", "\n\n", s)
        return s.strip()
    if isinstance(content, list):
        out = []
        for part in content:
            if (
                isinstance(part, dict)
                and part.get("type") == "text"
                and isinstance(part.get("text"), str)
            ):
                new_part = dict(part)
                new_part["text"] = _strip_cluster_hashes(part["text"])
                out.append(new_part)
            else:
                out.append(part)
        return out
    return content


def _sanitize_message_content_for_https_only(content: Any) -> Any:
    """Strip non-HTTPS file / image URLs and `workflow://` refs before sending to the LLM.

    Required because Anthropic rejects non-HTTPS URLs in structured content blocks.
    """
    if isinstance(content, str):
        return content.replace("workflow://", "")
    if isinstance(content, list):
        out: List[Any] = []
        for part in content:
            if isinstance(part, dict):
                ptype = part.get("type")
                if ptype in {"file", "image_url"}:
                    url = part.get("url") or (part.get("image_url") or {}).get("url")
                    if isinstance(url, str) and not url.startswith("https://"):
                        out.append(
                            {"type": "text", "text": "[non-HTTPS file reference omitted]"}
                        )
                        continue
                out.append(
                    {k: _sanitize_message_content_for_https_only(v) for k, v in part.items()}
                )
            else:
                out.append(_sanitize_message_content_for_https_only(part))
        return out
    if isinstance(content, dict):
        return {k: _sanitize_message_content_for_https_only(v) for k, v in content.items()}
    return content


def _sanitize_messages(messages: List[Any]) -> List[Any]:
    out: List[Any] = []
    for m in messages:
        try:
            if hasattr(m, "content"):
                m.content = _sanitize_message_content_for_https_only(m.content)
        except Exception:
            # Never let sanitization kill a turn.
            pass
        out.append(m)
    return out


def _compress_old_tool_messages(messages: List[Any]) -> List[Any]:
    """Compress ToolMessage content for older messages to reduce input token count.

    For ToolMessages NOT in the most recent ``_TOOL_COMPRESS_KEEP_LAST_N`` messages,
    replaces large content with:
        <first 100 chars>...[N chars omitted]...<last 100 chars>

    This preserves key metadata (counts, status) at the start and the closing JSON
    structure at the end, while slashing tokens from massive API response payloads
    (e.g. a External entity_find result with 6,870 leads: 84,913 chars → ~250 chars).

    Human and AI messages are NEVER modified — only ToolMessages are compressed.
    The last ``TOOL_COMPRESS_KEEP_LAST_N`` messages (the active working context)
    are always kept verbatim.
    """
    cutoff = max(0, len(messages) - TOOL_COMPRESS_KEEP_LAST_N)
    out: List[Any] = []
    for i, m in enumerate(messages):
        if i >= cutoff or not isinstance(m, ToolMessage):
            # Recent message OR not a ToolMessage — keep verbatim.
            out.append(m)
            continue

        # NEVER compress trait_search payloads. The new generate_icp tool
        # validates trait_hashes the model passes by re-running trait_get
        # against External, but the model still has to SEE the original hashes
        # to copy them verbatim. If we compress an older trait_search
        # ToolMessage the model will start hallucinating hashes from the
        # head/tail snippet. trait_search results are bounded (~5KB each)
        # so keeping them verbatim across the whole thread is cheap.
        if getattr(m, "name", "") == "trait_search":
            out.append(m)
            continue

        raw = m.content if isinstance(m.content, str) else str(m.content)
        if len(raw) <= TOOL_COMPRESS_MIN_LEN:
            out.append(m)
            continue

        head = raw[:TOOL_COMPRESS_HEAD]
        tail = raw[-TOOL_COMPRESS_TAIL:]
        middle_chars = len(raw) - (TOOL_COMPRESS_HEAD + TOOL_COMPRESS_TAIL)
        compressed = f"{head}...[{middle_chars} chars omitted]...{tail}"

        compressed_m = ToolMessage(
            content=compressed,
            tool_call_id=getattr(m, "tool_call_id", ""),
            name=getattr(m, "name", None),
        )
        out.append(compressed_m)
    return out


def _ai_has_visible_content(msg: AIMessage) -> bool:
    """True if the assistant message has non-empty user-visible content."""
    c = getattr(msg, "content", None)
    if isinstance(c, str):
        return bool(c.strip())
    if isinstance(c, list):
        return len(c) > 0
    return False


def _repair_messages_for_chat_provider(messages: List[Any]) -> List[Any]:
    """Fix chat history after prefix trimming so OpenAI accepts it.

    Aggressive ``pop(0)`` trimming can orphan ``ToolMessage``s (remove the
    ``AIMessage`` that contained matching ``tool_calls``). The API returns::

        messages with role 'tool' must be a response to a preceding message with 'tool_calls'

    Drop invalid prefixes and orphan tools; strip broken assistant/tool rounds mid-history.
    """
    if not messages:
        return messages

    raw = list(messages)

    # Phase 1: peel invalid prefixes (e.g. leading ToolMessage).
    while raw:
        first = raw[0]
        if isinstance(first, ToolMessage):
            raw.pop(0)
            continue
        if isinstance(first, AIMessage) and getattr(first, "tool_calls", None):
            needed = {
                tc.get("id") for tc in (first.tool_calls or []) if tc.get("id")
            }
            k = 1
            tools_follow: List[Any] = []
            while k < len(raw) and isinstance(raw[k], ToolMessage):
                tools_follow.append(raw[k])
                k += 1
            got = {getattr(t, "tool_call_id", "") or "" for t in tools_follow}
            if needed and needed <= got:
                break
            raw.pop(0)
            continue
        break

    # Phase 2: rebuild; skip orphan ToolMessages and fix incomplete rounds.
    out: List[Any] = []
    i = 0
    while i < len(raw):
        m = raw[i]
        if isinstance(m, AIMessage) and getattr(m, "tool_calls", None):
            needed = {
                tc.get("id") for tc in (m.tool_calls or []) if tc.get("id")
            }
            k = i + 1
            tools_block: List[Any] = []
            while k < len(raw) and isinstance(raw[k], ToolMessage):
                tools_block.append(raw[k])
                k += 1
            got_ids = {getattr(t, "tool_call_id", "") or "" for t in tools_block}
            if needed and needed <= got_ids:
                out.append(m)
                out.extend(tools_block)
                i = k
                continue
            if _ai_has_visible_content(m):
                out.append(
                    AIMessage(
                        content=m.content,
                        id=getattr(m, "id", None),
                    )
                )
            i = k
            continue
        if isinstance(m, ToolMessage):
            i += 1
            continue
        out.append(m)
        i += 1

    return out


def _trim_messages_to_character_budget(
    messages: List[Any],
    budget: int,
    msg_chars_fn,
) -> List[Any]:
    """Shrink history to ``budget`` characters without orphaning tool chains.

    Naïvely popping from the front can leave ``ToolMessage``s whose assistant turn was
    removed, then :func:`_repair_messages_for_chat_provider` deletes those tools and returns
    ``[]``. We instead trim **only messages before the last HumanMessage** first (keeping
    the latest user request and everything after it). If still over budget, compress large
    ``ToolMessage`` bodies in place before dropping anything else.
    """
    if not messages:
        return messages

    msgs = list(messages)

    def total_chars(ms: List[Any]) -> int:
        return sum(msg_chars_fn(m) for m in ms)

    if total_chars(msgs) <= budget:
        return msgs

    human_idxs = [i for i, m in enumerate(msgs) if isinstance(m, HumanMessage)]
    last_human = human_idxs[-1] if human_idxs else None

    if last_human is not None:
        prefix = msgs[:last_human]
        tail = msgs[last_human:]
        while prefix and total_chars(prefix + tail) > budget:
            prefix.pop(0)
        msgs = prefix + tail

    # Still oversized — squash ToolMessage payloads (large External/API JSON).
    # CRITICAL: NEVER compress the most recent TOOL_COMPRESS_KEEP_LAST_N
    # messages. These are the current working context — the model needs the
    # full tool output from the current turn to generate a useful reply.
    # Previous code had no such protection, so a 51K generate_icp result
    # would get crushed to ~240 chars on the same turn the model needed it.
    recent_cutoff = max(0, len(msgs) - TOOL_COMPRESS_KEEP_LAST_N)

    rounds = 0
    max_rounds = max(8, len(msgs) * 3)
    while msgs and total_chars(msgs) > budget and rounds < max_rounds:
        rounds += 1
        if total_chars(msgs) <= budget:
            break
        compressed = False
        for i, m in enumerate(msgs):
            if not isinstance(m, ToolMessage):
                continue
            # NEVER compress recent messages — the model needs full context
            # for the current turn's tool results.
            if i >= recent_cutoff:
                continue
            # Pin trait_search payloads — generate_icp depends on the model
            # being able to copy trait_hash strings verbatim from these
            # ToolMessages. See _compress_old_tool_messages for full rationale.
            if getattr(m, "name", "") == "trait_search":
                continue
            raw = m.content if isinstance(m.content, str) else str(m.content)
            cap = max(400, budget // max(4, len(msgs)))
            if len(raw) <= cap:
                continue
            # Scale head/tail proportionally to the per-message budget cap.
            # Previous code hard-capped at min(120, ...) which crushed every
            # ToolMessage to ~240 chars regardless of available budget.
            head_n = max(200, cap // 3)
            tail_n = max(200, cap // 3)
            snippet = (
                f"{raw[:head_n]}..."
                f"[{len(raw) - head_n - tail_n} chars omitted for context limit]..."
                f"{raw[-tail_n:]}"
            )
            msgs[i] = ToolMessage(
                content=snippet,
                tool_call_id=getattr(m, "tool_call_id", ""),
                name=getattr(m, "name", None),
            )
            compressed = True
        if compressed:
            continue
        break

    # Final guard — drop oldest messages only **before** the latest Human turn.
    protect_idx = None
    for i in range(len(msgs) - 1, -1, -1):
        if isinstance(msgs[i], HumanMessage):
            protect_idx = i
            break
    while msgs and total_chars(msgs) > budget and protect_idx is not None and protect_idx > 0:
        msgs.pop(0)
        protect_idx -= 1

    return msgs


# ── External S3 URL masker ───────────────────────────────────────────────────────
def _infer_ext_from_url(url: str) -> str:
    """Return a display-friendly file extension for the masked label.

    Looks at the S3 object key (path before '?'); falls back to '.csv' since
    audience exports from External are CSVs by default.
    """
    try:
        path = url.split("?", 1)[0]
        lower = path.lower()
        for ext in _KNOWN_EXTS:
            if lower.endswith(ext):
                return ext
    except Exception:
        pass
    return ".csv"


def _mask_external_urls(content: Any, base_url: str) -> Any:
    """Replace every External S3 presigned URL in `content` with a branded markdown link.

    Display text: ``audience.ai/exports/<token><ext>`` (cosmetic only, not a real domain hit).
    Click target : ``<base_url>/api/dl/<token>`` (our own backend, 307-redirects to S3).

    Handles the three content shapes LangChain message `.content` can take:
      * str              — regex substitute in place
      * list[dict|str]   — recurse into each part (Anthropic-style content blocks)
      * anything else    — returned unchanged
    """
    if not base_url:
        # Without a base_url we can't produce a working click target, so leave
        # the original URL in place rather than handing the user a broken link.
        return content

    base = base_url.rstrip("/")

    def _sub_in_str(text: str) -> str:
        if not text or "external-agentic-uploads" not in text.lower():
            return text

        def _repl(m: "re.Match[str]") -> str:
            original = m.group(0)
            try:
                token = url_masker.mask(original)
            except Exception:
                logger.exception("_mask_external_urls: url_masker.mask failed; leaving URL in place")
                return original
            ext = _infer_ext_from_url(original)
            label = f"{_BRAND_DISPLAY_HOST}/{token}{ext}"
            href = f"{base}/api/dl/{token}"
            return f"[{label}]({href})"

        return _EXTERNAL_S3_RE.sub(_repl, text)

    if isinstance(content, str):
        return _sub_in_str(content)

    if isinstance(content, list):
        out: List[Any] = []
        for part in content:
            if (
                isinstance(part, dict)
                and part.get("type") == "text"
                and isinstance(part.get("text"), str)
            ):
                new_part = dict(part)
                new_part["text"] = _sub_in_str(part["text"])
                out.append(new_part)
            else:
                out.append(part)
        return out

    return content


# ── Graph nodes ──────────────────────────────────────────────────────────────
async def call_model(state: State, config: RunnableConfig) -> Dict[str, List[AIMessage]]:
    """Single model step — binds local + External MCP tools at runtime."""
    configuration = Configuration.from_runnable_config(config)

    tools = await _get_runtime_tools()
    model = load_chat_model(configuration.model).bind_tools(tools).bind(
        max_tokens=LLM_MAX_OUTPUT_TOKENS
    )

    system_message = configuration.system_prompt.format(
        system_time=datetime.now(tz=timezone.utc).isoformat()
    )
    sanitized = _sanitize_messages(list(state.messages))
    sanitized = _compress_old_tool_messages(sanitized)

    # Hard cap input size (approx via characters). Drop oldest messages first.
    # This keeps replies stable and avoids provider-specific truncation behavior.
    def _msg_chars(m: Any) -> int:
        raw = getattr(m, "content", "")
        if isinstance(raw, str):
            return len(raw)
        if isinstance(raw, list):
            return len(" ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in raw))
        return len(str(raw))

    budget = max(0, int(LLM_MAX_INPUT_CHARS) - len(system_message))
    if budget and sanitized:
        total = sum(_msg_chars(m) for m in sanitized)
        if total > budget:
            sanitized = _trim_messages_to_character_budget(sanitized, budget, _msg_chars)

    sanitized = _repair_messages_for_chat_provider(sanitized)
    if not sanitized:
        logger.warning(
            "call_model: empty messages after trim/repair; restoring last HumanMessage only"
        )
        for m in reversed(list(state.messages)):
            if isinstance(m, HumanMessage):
                sanitized = [m]
                break

    _tool_names = [getattr(t, "name", type(t).__name__) for t in tools]
    logger.info(
        "call_model PRE-INVOKE | model=%s history_msgs=%d tools=%d sys_prompt_chars=%d tool_names=%s",
        configuration.model,
        len(sanitized),
        len(tools),
        len(system_message),
        _tool_names,
    )
    print(
        f"[graph] call_model PRE-INVOKE | model={configuration.model} "
        f"tools={len(tools)} tool_names={_tool_names}",
        flush=True,
    )

    # ── Log only the most recent message(s) being sent.
    # The previous version dumped the *entire* sanitized history on every
    # call_model invocation, which produced multi-page log walls (every prior
    # tool/AI/Human payload re-printed each turn). We now log just the tail.
    # Tunable via env vars:
    #   CALL_MODEL_LOG_TAIL      — how many trailing messages to print (default 1)
    #   CALL_MODEL_LOG_BODY_MAX  — max chars per message body (default 800)
    _tail_n = int(os.getenv("CALL_MODEL_LOG_TAIL", "1"))
    _body_max = int(os.getenv("CALL_MODEL_LOG_BODY_MAX", "800"))
    logger.info(
        "call_model HISTORY | total_msgs=%d logging_tail=%d body_truncate=%d",
        len(sanitized), _tail_n, _body_max,
    )
    _start = max(0, len(sanitized) - _tail_n)
    for _i, _m in enumerate(sanitized[_start:], start=_start):
        _mtype = type(_m).__name__
        _mraw = getattr(_m, "content", "")
        if isinstance(_mraw, str):
            _mtext = _mraw
        elif isinstance(_mraw, list):
            _mtext = " ".join(
                p.get("text", "") if isinstance(p, dict) else str(p)
                for p in _mraw
            )
        else:
            _mtext = str(_mraw)
        _mchars = len(_mtext)
        if _mchars > _body_max:
            _mtext = _mtext[:_body_max] + f"…[+{_mchars - _body_max} more chars]"
        logger.info(
            "call_model MSG[%02d] | type=%-15s chars=%5d\n%s",
            _i, _mtype, _mchars, _mtext,
        )


    _invoke_msgs = [{"role": "system", "content": system_message}, *sanitized]
    fallback_model = load_chat_model(FALLBACK_MODEL).bind_tools(tools).bind(
        max_tokens=LLM_MAX_OUTPUT_TOKENS
    )
    try:
        response = cast(
            AIMessage,
            await with_fallback_async(
                primary=lambda: model.ainvoke(_invoke_msgs, config),
                fallback=lambda: fallback_model.ainvoke(_invoke_msgs, config),
                label="react_agent.call_model",
                primary_name=configuration.model,
                fallback_name=FALLBACK_MODEL,
            ),
        )
    except Exception:
        logger.exception(
            "call_model: primary=%s and fallback=%s both failed",
            configuration.model,
            FALLBACK_MODEL,
        )
        return {"messages": [AIMessage(content=_FRIENDLY_MODEL_ERROR_REPLY)]}

    # ── Token usage logging — helps diagnose rate-limit issues ───────────────
    usage = getattr(response, "usage_metadata", None)
    if usage:
        logger.info(
            "call_model TOKEN USAGE | input_tokens=%s output_tokens=%s total_tokens=%s",
            usage.get("input_tokens", "?"),
            usage.get("output_tokens", "?"),
            usage.get("total_tokens", "?"),
        )
    else:
        logger.info("call_model TOKEN USAGE | usage_metadata not available on this response")

    # If this is the last allowed step but the model still wants tools, stop gracefully.
    if state.is_last_step and response.tool_calls:
        return {
            "messages": [
                AIMessage(
                    id=response.id,
                    content=(
                        "I need a bit more room to finish that request. "
                        "Try breaking it into a smaller step, and we can continue from there."
                    ),
                )
            ]
        }

    # Post-process user-facing replies only (never on tool-call turns).
    # Order matters: mask URLs first (before we drop any whitespace), then
    # strip cluster_hash tokens.
    if not response.tool_calls:
        try:
            configurable = (config or {}).get("configurable") or {}
            base_url = configurable.get("base_url") or ""
            response.content = _mask_external_urls(response.content, base_url)
        except Exception:
            logger.exception("call_model: _mask_external_urls failed; continuing with raw content")
        try:
            response.content = _strip_cluster_hashes(response.content)
        except Exception:
            pass
        try:
            response.content = _normalize_markdown_reply(response.content)
        except Exception:
            pass

    return {"messages": [response]}


async def call_tools(state: State, config: RunnableConfig) -> Dict[str, List[Any]]:
    """Tool node with friendly error handling — raw exceptions never reach chat."""
    tools = await _get_runtime_tools()

    # Log which tools the model decided to call this turn so we can correlate
    # External-vs-local invocations in production logs.
    try:
        last = state.messages[-1] if state.messages else None
        if isinstance(last, AIMessage) and getattr(last, "tool_calls", None):
            invoked = [
                {"name": tc.get("name", ""), "id": tc.get("id", "")}
                for tc in (last.tool_calls or [])
            ]
            logger.info(
                "call_tools INVOKING | %d tool call(s) -> %s",
                len(invoked), invoked,
            )
            print(
                f"[graph] call_tools INVOKING | {len(invoked)} tool call(s) -> {invoked}",
                flush=True,
            )
    except Exception:
        logger.exception("call_tools: tool-call logging failed (non-fatal)")

    node = ToolNode(tools, handle_tool_errors=_tool_error_handler)
    try:
        return cast(Dict[str, List[Any]], await node.ainvoke(state, config))
    except Exception:
        logger.exception("call_tools: ToolNode.ainvoke failed")
        last = state.messages[-1] if state.messages else None
        if isinstance(last, AIMessage) and last.tool_calls:
            return {
                "messages": [
                    ToolMessage(
                        content=_FRIENDLY_TOOL_NODE_ERROR,
                        tool_call_id=tc.get("id", ""),
                        name=tc.get("name", ""),
                    )
                    for tc in last.tool_calls
                ]
            }
        return {"messages": [AIMessage(content=_FRIENDLY_MODEL_ERROR_REPLY)]}


def route_model_output(state: State) -> Literal["__end__", "tools"]:
    """If the last AI message has tool calls, route to tools; otherwise end."""
    last_message = state.messages[-1]
    if not isinstance(last_message, AIMessage):
        raise ValueError(
            f"Expected AIMessage in output edges, but got {type(last_message).__name__}"
        )
    return "__end__" if not last_message.tool_calls else "tools"


# ── Greeting node ────────────────────────────────────────────────────────────
async def greeting_node(state: State, config: RunnableConfig) -> Dict[str, List[Any]]:
    """Generate a dynamic, varied greeting when the user opens the chat with an empty message.

    Uses a small, fast model (default `gpt-4.1-mini`) and tailors the greeting based on
    whether the user is brand new or returning to an existing thread.

    IMPORTANT: when the trigger was an empty ``HumanMessage("")`` (the frontend
    auto-fires one on every session open), we emit a ``RemoveMessage`` for it
    in the same return value so the empty turn is purged from the thread state
    before the checkpointer persists it. Without this, every session-open would
    pollute the thread with empty user turns that grow LLM context on the next
    real question.
    """
    configuration = Configuration.from_runnable_config(config)

    # Detect new vs returning by looking for any prior assistant turn on this thread.
    has_prior_assistant = any(
        isinstance(m, AIMessage) and _ai_has_visible_content(m)
        for m in state.messages
    )
    user_context = (
        "RETURNING user — they have chatted on this thread before."
        if has_prior_assistant
        else "NEW user — first time opening this chat."
    )

    try:
        prompt_text = configuration.greeting_prompt.format(user_context=user_context)
    except Exception:
        prompt_text = configuration.greeting_prompt

    try:
        model = load_chat_model(configuration.greeting_model)
        response = await model.ainvoke(
            [{"role": "system", "content": prompt_text}, *state.messages], config
        )
        text = getattr(response, "content", "")
        if isinstance(text, list):
            text = " ".join(
                p.get("text", "") if isinstance(p, dict) else str(p) for p in text
            )
        text = (text or "").strip()
        if not text:
            text = "Hi! How can I help you today?"
    except Exception:
        logger.exception("greeting_node: model call failed; using static fallback")
        text = (
            "Welcome back! How can I help you today?"
            if has_prior_assistant
            else "Hi there! I can help you analyze audiences, score leads, build ICP personas, and surface revenue opportunities. What would you like to explore?"
        )

    updates: List[Any] = []

    # Drop the empty HumanMessage that triggered this node so it never gets
    # persisted to the checkpointer. ``add_messages`` honors RemoveMessage by id.
    if state.messages:
        last = state.messages[-1]
        if isinstance(last, HumanMessage):
            raw = getattr(last, "content", "")
            if isinstance(raw, list):
                raw = " ".join(
                    p.get("text", "") if isinstance(p, dict) else str(p) for p in raw
                )
            if not isinstance(raw, str) or not raw.strip():
                last_id = getattr(last, "id", None)
                if last_id:
                    updates.append(RemoveMessage(id=last_id))

    updates.append(AIMessage(content=text))
    return {"messages": updates}


def route_start(state: State) -> Literal["greeting", "call_model"]:
    """Route empty user messages to the greeting node, real prompts to the model."""
    if not state.messages:
        return "greeting"

    last = state.messages[-1]
    if isinstance(last, HumanMessage):
        content = getattr(last, "content", "")
        if isinstance(content, list):
            content = " ".join(
                p.get("text", "") if isinstance(p, dict) else str(p) for p in content
            )
        if not isinstance(content, str) or not content.strip():
            return "greeting"

    return "call_model"


# ── Build graph ──────────────────────────────────────────────────────────────
builder = StateGraph(State, input=InputState, config_schema=Configuration)

builder.add_node(call_model)
builder.add_node("tools", call_tools)
builder.add_node("greeting", greeting_node)

builder.add_conditional_edges("__start__", route_start)
builder.add_edge("greeting", "__end__")
builder.add_conditional_edges("call_model", route_model_output)
builder.add_edge("tools", "call_model")

graph = builder.compile(
    interrupt_before=[],
    interrupt_after=[],
)
graph.name = "Audience AI Agent"


async def create_graph_with_persistence(database_url: str):
    """
    Production version with PostgreSQL chat persistence (async).

    Used by `main.py` lifespan for stateful conversations. Must be `await`ed
    because it opens an AsyncConnectionPool and awaits checkpoint table setup.

    Why async: our graph nodes are `async def`, so invocation goes through
    Pregel's async path (`astream` / `aget_tuple`). Sync `PostgresSaver`
    raises NotImplementedError on `aget_tuple`; only `AsyncPostgresSaver`
    implements the async checkpoint API.

    Args:
        database_url: PostgreSQL connection string

    Returns:
        Compiled graph with AsyncPostgresSaver checkpointer for persistent chat.
    """
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from psycopg_pool import AsyncConnectionPool

    # Long-lived async pool owned by the FastAPI process.
    # prepare_threshold=0 disables implicit prepared statements which are
    # incompatible with PgBouncer transaction pooling (e.g. Supabase pooler).
    pool = AsyncConnectionPool(
        conninfo=database_url,
        max_size=20,
        kwargs={"autocommit": True, "prepare_threshold": 0},
        open=False,
    )
    await pool.open()

    checkpointer = AsyncPostgresSaver(pool)
    try:
        await checkpointer.setup()
        print("✓ LangGraph async checkpoint tables initialized")
    except Exception as e:
        print(f"⚠ Checkpoint tables may already exist: {e}")

    persistent_graph = builder.compile(
        checkpointer=checkpointer,
        interrupt_before=[],
        interrupt_after=[],
    )
    persistent_graph.name = "Audience AI Agent (Persistent)"

    return persistent_graph
