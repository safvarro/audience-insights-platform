"""
Chat Routes
AI chat endpoints using the persistent chat agent — fully ported from old api_server.py
"""
import asyncio
import json
import logging
import os
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

from langchain_core.messages import AIMessage, ToolMessage

from fastapi import APIRouter, HTTPException, Body, Request, Depends, Query
from fastapi.responses import HTMLResponse, StreamingResponse

from routes.dependencies import get_data_source_header
from routes.schemas import RenameSessionRequest
from core.config import SKIP_AUTH, LANGGRAPH_RECURSION_LIMIT
from core.markdown_tables import repair_glued_gfm_tables
from database import get_db
from sqlalchemy.orm import Session as DBSession
from services import chat_session_service

logger = logging.getLogger(__name__)

router = APIRouter()

# Global chat agent will be initialized in main.py lifespan
chat_agent = None


def set_chat_agent(agent):
    """Set the global chat agent instance"""
    global chat_agent
    chat_agent = agent


def _message_text_content(msg: Any) -> str:
    """Normalize LangChain message content to plain text."""
    raw = getattr(msg, "content", None)
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw.strip()
    if isinstance(raw, list):
        parts: List[str] = []
        for block in raw:
            if isinstance(block, dict):
                if block.get("type") == "text" and block.get("text"):
                    parts.append(str(block["text"]))
                elif isinstance(block.get("text"), str):
                    parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts).strip()
    return str(raw).strip()


def _extract_reply_from_agent_messages(messages: List[Any]) -> str:
    """Pick assistant text shown after tools run — avoids empty replies when last AI turn has no prose."""
    if not messages:
        return ""

    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            txt = _message_text_content(msg)
            if txt:
                return repair_glued_gfm_tables(txt)

    # Fallback: surface the latest tool output (e.g. generate_leads success string).
    for msg in reversed(messages):
        if isinstance(msg, ToolMessage):
            tc = getattr(msg, "content", None)
            if isinstance(tc, str) and tc.strip():
                out = tc.strip()
                if len(out) > 16000:
                    out = out[:16000] + "\n\n… (truncated)"
                return repair_glued_gfm_tables(out)

    last = messages[-1]
    txt = _message_text_content(last)
    return repair_glued_gfm_tables(txt) if txt else "I'm not sure how to respond to that."


def _format_messages(lc_messages, checkpoint_ts=None) -> list:
    """Format LangChain message objects into plain dicts."""
    history = []
    for msg in lc_messages:
        if not hasattr(msg, "type"):
            continue
        if msg.type not in ("human", "ai"):
            continue
        body = _message_text_content(msg)
        if not body:
            continue
        history.append({
            "role": "user" if msg.type == "human" else "assistant",
            "content": repair_glued_gfm_tables(body),
            "created_at": checkpoint_ts,
        })
    return history


async def _fetch_chat_messages(session_id: str) -> list:
    """
    Fetch chat messages for a session from LangGraph.

    Primary path  : reads via chat_agent.aget_state() (AsyncPostgresSaver).
    Fallback path : queries the Postgres checkpointer tables directly via sync PostgresSaver.
    """
    global chat_agent

    # Primary: use the live LangGraph agent (async because our graph uses AsyncPostgresSaver)
    if chat_agent:
        try:
            config = {"configurable": {"thread_id": session_id}}
            state_snapshot = await chat_agent.aget_state(config)

            if not state_snapshot or not state_snapshot.values:
                return []

            lc_messages = state_snapshot.values.get("messages", [])

            checkpoint_ts = None
            try:
                ts = state_snapshot.metadata.get("created_at") if state_snapshot.metadata else None
                checkpoint_ts = ts.isoformat() if hasattr(ts, "isoformat") else ts
            except Exception:
                pass

            return _format_messages(lc_messages, checkpoint_ts)

        except Exception as primary_err:
            logger.warning(
                f"_fetch_chat_messages primary path failed for session '{session_id}': "
                f"{primary_err} — trying direct DB fallback"
            )

    # Fallback: query Postgres checkpointer tables directly
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return []

    try:
        import psycopg
        from langgraph.checkpoint.postgres import PostgresSaver

        conn = psycopg.connect(database_url, autocommit=True)
        try:
            checkpointer = PostgresSaver(conn)
            config = {"configurable": {"thread_id": session_id}}

            checkpoint_tuple = checkpointer.get_tuple(config)
            if not checkpoint_tuple:
                return []

            checkpoint_data = checkpoint_tuple.checkpoint or {}
            channel_values = checkpoint_data.get("channel_values", {})
            raw_messages = channel_values.get("messages", [])

            checkpoint_ts = None
            try:
                meta = checkpoint_tuple.metadata or {}
                ts = meta.get("created_at") or getattr(checkpoint_tuple, "created_at", None)
                checkpoint_ts = ts.isoformat() if hasattr(ts, "isoformat") else str(ts) if ts else None
            except Exception:
                pass

            history = []
            for msg in raw_messages:
                if hasattr(msg, "type"):
                    if msg.type not in ("human", "ai") or not msg.content:
                        continue
                    role = "user" if msg.type == "human" else "assistant"
                    history.append({"role": role, "content": msg.content, "created_at": checkpoint_ts})
                elif isinstance(msg, dict):
                    msg_type = msg.get("type") or msg.get("role", "")
                    if msg_type not in ("human", "ai", "user", "assistant"):
                        continue
                    content = msg.get("content", "")
                    if not content:
                        continue
                    role = "user" if msg_type in ("human", "user") else "assistant"
                    history.append({"role": role, "content": content, "created_at": checkpoint_ts})

            return history
        finally:
            conn.close()

    except Exception as fallback_err:
        logger.error(
            f"_fetch_chat_messages fallback failed for session '{session_id}': {fallback_err}"
        )
        return []


@router.get("/chat/sessions")
async def list_chat_sessions(
    clerk_user_id: str = Query(..., description="Clerk user ID to list sessions for"),
    db: DBSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    List all chat sessions belonging to a Clerk user.

    Returns sessions ordered by most recently updated first.
    """
    sessions = chat_session_service.list_user_sessions(db, clerk_user_id)
    return {
        "clerk_user_id": clerk_user_id,
        "total": len(sessions),
        "sessions": sessions,
    }


@router.get("/chat/sessions/{session_id}")
async def get_chat_session(
    session_id: str,
    clerk_user_id: str = Query(..., description="Clerk user ID for ownership verification"),
    db: DBSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get a specific chat session with full message history.

    Verifies ownership by checking clerk_user_id matches.
    Returns 404 if session not found or does not belong to the user.
    """
    global chat_agent

    session = chat_session_service.get_session(db, session_id, clerk_user_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Fetch message history from LangGraph
    messages = await _fetch_chat_messages(session_id)
    session["message_count"] = len(messages)
    session["messages"] = messages
    return session


@router.delete("/chat/sessions/{session_id}", status_code=204)
async def delete_chat_session_endpoint(
    session_id: str,
    clerk_user_id: str = Query(..., description="Clerk user ID for ownership verification"),
    db: DBSession = Depends(get_db),
):
    """
    Delete a chat session.

    Verifies ownership by checking clerk_user_id matches.
    Returns 204 if deleted, 404 if session not found or does not belong to the user.
    """
    deleted = chat_session_service.delete_session(db, session_id, clerk_user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")
    return


@router.patch("/chat/sessions/{session_id}")
async def rename_chat_session_endpoint(
    session_id: str,
    body: RenameSessionRequest,
    db: DBSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Rename a chat session.

    Verifies ownership by checking clerk_user_id in the request body.
    Returns the updated session dict, or 404 if not found / wrong user.
    """
    updated = chat_session_service.rename_session(db, session_id, body.clerk_user_id, body.title)
    if not updated:
        raise HTTPException(status_code=404, detail="Session not found")
    return updated


@router.get("/chat/history/{session_id}")
async def get_chat_history_messages(session_id: str) -> Dict[str, Any]:
    """Return persisted LangGraph messages for a thread (used by icp_chat.html)."""
    messages = await _fetch_chat_messages(session_id)
    return {"session_id": session_id, "messages": messages}


@router.post("/chat")
async def chat_with_agent(
    request: Request,
    session_id: str = Body(...),
    message: str = Body(""),
    clerk_user_id: str = Body(...),
    data_source: str = Depends(get_data_source_header),
    db: DBSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Send a message to the AI chat agent.

    Requires:
        - Data-Source header (e.g. 'zoom-info', 'indy-11')
        - session_id: Unique session identifier for conversation continuity
        - message: User's message to send to the agent
        - clerk_user_id: Clerk user ID for session ownership

    Returns:
        Reply from the AI agent with session info and timestamp.
    """
    global chat_agent

    if not chat_agent:
        raise HTTPException(
            status_code=503,
            detail="Chat service not initialized. Check server logs."
        )

    # Check if this is a new session (first message)
    is_new_session = chat_session_service.get_session(db, session_id, clerk_user_id) is None

    if is_new_session:
        chat_session_service.create_session(db, session_id, clerk_user_id)

    try:
        # All greetings (empty messages and "hi"/"hello"/etc.) now flow through the
        # graph's greeting node, which generates a dynamic welcome via gpt-4.1-mini.
        # The old static START_TEXT_V2 fast-path has been removed.

        # Auto-detect base URL from request so agent can construct CSV download links
        base_url = str(request.base_url).rstrip('/')

        config = {
            "recursion_limit": LANGGRAPH_RECURSION_LIMIT,
            "configurable": {
                "thread_id": session_id,
                "base_url": base_url,
                "data_source": data_source
            },
        }

        result = await chat_agent.ainvoke(
            {"messages": [{"role": "user", "content": message}]},
            config=config
        )

        messages = result.get("messages", [])
        reply = _extract_reply_from_agent_messages(messages)

        # Generate title when the session still has no meaningful title.
        # The old guard (is_new_session) never fired because the greeting
        # call (empty message) already flipped is_new_session to False.
        # Now we check the DB: if title is None/empty/"New Chat", generate one
        # on the first real user message regardless of session age.
        if message and message.strip() and reply:
            session_record = chat_session_service.get_session(db, session_id, clerk_user_id)
            current_title = (session_record or {}).get("title") or ""
            if not current_title.strip() or current_title.strip().lower() in ("new chat", "new_chat"):
                chat_session_service.generate_and_save_title(db, session_id, clerk_user_id, message, reply)

        return {
            "session_id": session_id,
            "reply": reply,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")


def _sse(event: str, payload: Dict[str, Any]) -> str:
    """Format a single Server-Sent Events frame. `default=str` keeps the
    encoder forgiving of non-JSON-native values that can show up inside
    LangGraph tool inputs (datetimes, BaseModels, etc.)."""
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def _extract_stream_text(chunk: Any) -> str:
    """Pull plain text out of a LangChain streaming chunk. Content can be
    a str (OpenAI) or a list of typed blocks (Anthropic-style)."""
    if chunk is None:
        return ""
    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") == "text" and block.get("text"):
                    parts.append(str(block["text"]))
                elif isinstance(block.get("text"), str):
                    parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "".join(parts)
    return ""


@router.post("/chat/stream")
async def chat_with_agent_stream(
    request: Request,
    session_id: str = Body(...),
    message: str = Body(""),
    clerk_user_id: str = Body(...),
    data_source: str = Depends(get_data_source_header),
    db: DBSession = Depends(get_db),
):
    """
    Stream a response from the persistent chat agent over Server-Sent Events.

    Same auth + body shape as POST /api/chat. Emits four event types:
      - thinking : { type: "tool_call",  tool, args }   on tool start
      - thinking : { type: "tool_result", tool, status: "done" } on tool end
      - token    : { content }                          on each non-empty LLM chunk
      - done     : { session_id, timestamp }            once after the stream ends
      - error    : { message }                          on stream failure

    POST /api/chat is preserved as-is (still used by the Slack bot).
    """
    global chat_agent

    if not chat_agent:
        raise HTTPException(
            status_code=503,
            detail="Chat service not initialized. Check server logs."
        )

    is_new_session = chat_session_service.get_session(db, session_id, clerk_user_id) is None
    if is_new_session:
        chat_session_service.create_session(db, session_id, clerk_user_id)

    base_url = str(request.base_url).rstrip('/')
    config = {
        "recursion_limit": LANGGRAPH_RECURSION_LIMIT,
        "configurable": {
            "thread_id": session_id,
            "base_url": base_url,
            "data_source": data_source,
        },
    }

    async def event_generator():
        request_start = time.perf_counter()
        ttft_emitted = False

        # NOTE
        # Empty messages and short greetings ("hi", "hello", …) are now handled
        # by the graph's greeting node, which produces a dynamic, varied welcome
        # streamed token-by-token via gpt-4.1-mini.

        collected: List[str] = []

        try:
            async for ev in chat_agent.astream_events(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
                version="v2",
            ):
                if await request.is_disconnected():
                    return

                kind = ev.get("event")
                name = ev.get("name", "") or ""
                data = ev.get("data") or {}

                if kind == "on_tool_start":
                    yield _sse("thinking", {
                        "type": "tool_call",
                        "tool": name,
                        "args": data.get("input") or {},
                    })
                elif kind == "on_tool_end":
                    yield _sse("thinking", {
                        "type": "tool_result",
                        "tool": name,
                        "status": "done",
                    })
                elif kind == "on_chat_model_stream":
                    text = _extract_stream_text(data.get("chunk"))
                    # Empty chunks during tool calls are expected — skip them.
                    if text:
                        if not ttft_emitted:
                            ttft_ms = int((time.perf_counter() - request_start) * 1000)
                            yield _sse("ttft", {"ttft_ms": ttft_ms})
                            ttft_emitted = True
                        collected.append(text)
                        yield _sse("token", {"content": text})
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.exception("Streaming error in /chat/stream")
            yield _sse("error", {"message": str(e)})
            return

        # Repair glued GFM tables on the collected reply for title generation only;
        # the per-token frames have already been delivered to the client verbatim.
        full_reply = repair_glued_gfm_tables("".join(collected)).strip()

        # Generate title when the session still has no meaningful title.
        # Check the DB: if title is None/empty/"New Chat", generate one
        # on the first real user message regardless of session age.
        if message and message.strip() and full_reply:
            try:
                session_record = chat_session_service.get_session(db, session_id, clerk_user_id)
                current_title = (session_record or {}).get("title") or ""
                if not current_title.strip() or current_title.strip().lower() in ("new chat", "new_chat"):
                    chat_session_service.generate_and_save_title(
                        db, session_id, clerk_user_id, message, full_reply
                    )
            except Exception as title_err:
                logger.warning(f"Title generation failed: {title_err}")

        yield _sse("done", {
            "session_id": session_id,
            "timestamp": datetime.utcnow().isoformat(),
        })

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# @router.get("/chat/{session_id}", response_class=HTMLResponse)
# async def serve_chat_interface(session_id: str):
#     """
#     Serve the chat HTML interface for a given session.

#     Loads templates/icp_chat.html and injects the session_id.
#     """
#     html_path = Path("templates/icp_chat.html")
#     if not html_path.exists():
#         return HTMLResponse(
#             f"<html><body><h1>Chat Interface (Coming Soon)</h1>"
#             f"<p>Session ID: {session_id}</p></body></html>",
#             status_code=404
#         )
#     with open(html_path) as f:
#         html_content = f.read()
#         html_content = html_content.replace("{{SESSION_ID}}", session_id)
#         html_content = html_content.replace("{{SKIP_AUTH}}", "true" if SKIP_AUTH else "false")
#         return HTMLResponse(content=html_content)
