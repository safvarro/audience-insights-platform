"""
Onboarding Chat Routes
LangGraph ReAct agent endpoint — mirrors routes/chat.py exactly.

The agent (created via create_react_agent in main.py lifespan) has two tools:
  • trait_search(query)                  — searches the External consumer trait graph
  • generate_personas(conversation_summary) — runs the full ICP pipeline

Conversation history is persisted via PostgresSaver (same checkpointer as the
chat agent). No separate state dict; LangGraph owns the thread history.

POST /api/onboarding-chat
  Body: { session_id, message, clerk_user_id? }
  Header: Data-Source: <name>
  Returns: { session_id, reply, timestamp, status, data }

GET /api/onboarding-chat/history/{session_id}
  Returns: { session_id, status, messages }
"""
import json
import logging
import traceback
from datetime import datetime
from typing import Dict, Any, Optional, List

from fastapi import APIRouter, HTTPException, Body, Request, Depends, Query
from sqlalchemy.orm import Session as DBSession

from routes.dependencies import get_data_source_header
from routes.chat import _extract_reply_from_agent_messages, _message_text_content
from core.markdown_tables import repair_glued_gfm_tables
from crud.data_sources import get_data_source_id_by_name
from database import SessionLocal, ICPTemplate, get_db
from services import chat_session_service

logger = logging.getLogger(__name__)

router = APIRouter()

# ─────────────────────────────────────────────────────────────
# Global agent — injected from main.py lifespan
# ─────────────────────────────────────────────────────────────
_onboarding_agent = None


def set_onboarding_agent(agent):
    """Called from main.py lifespan to inject the shared onboarding agent."""
    global _onboarding_agent
    _onboarding_agent = agent


# kept for backward-compat with main.py that calls set_onboarding_checkpointer
def set_onboarding_checkpointer(checkpointer, conv_graph):
    """Legacy — no-op; agent is now set via set_onboarding_agent."""
    pass


# ─────────────────────────────────────────────────────────────
# DB helper
# ─────────────────────────────────────────────────────────────

def _get_icp_data_for_session(session_id: str, data_source_id: int) -> Optional[Dict]:
    """Fetch the most recent ICPTemplate saved for this session (by workflow_id)."""
    db = SessionLocal()
    try:
        icp = (
            db.query(ICPTemplate)
            .filter(
                ICPTemplate.data_source_id == data_source_id,
                ICPTemplate.workflow_id == session_id,
                ICPTemplate.persona_generation_source == "ai_generated",
            )
            .order_by(ICPTemplate.created_at.desc())
            .first()
        )
        if not icp:
            return None
        return {
            "icp_template_id": icp.id,
            "audience_name":   icp.category,
            "personas":        icp.personas or [],
            "clusters":        icp.clusters or [],
            "icp_analysis":    icp.icp_analysis or {},
            "market_context":  icp.market_context or "",
        }
    except Exception as e:
        logger.error(f"_get_icp_data_for_session error: {e}")
        return None
    finally:
        db.close()


# ─────────────────────────────────────────────────────────────
# POST /onboarding-chat
# ─────────────────────────────────────────────────────────────

@router.post("/onboarding-chat")
async def onboarding_chat(
    request: Request,
    session_id: str = Body(...),
    message: str = Body(""),
    clerk_user_id: Optional[str] = Body(default=None),
    data_source: str = Depends(get_data_source_header),
    db: DBSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Send a message to the onboarding agent.

    Requires:
        - Data-Source header (e.g. 'zoom-info', 'indy-11')
        - session_id:    unique conversation thread ID
        - message:       non-empty user message (short greetings → welcome opener text)

    Returns:
        session_id, reply, timestamp, status ("onboarding"|"completed"), data
    """
    from services.onboarding_service import START_TEXT_V2, is_simple_greeting

    if not message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    if is_simple_greeting(message):
        return {
            "session_id": session_id,
            "reply": START_TEXT_V2,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "onboarding",
            "data": None,
        }

    if not _onboarding_agent:
        raise HTTPException(
            status_code=503,
            detail="Onboarding agent not initialized. Check server logs.",
        )

    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        raise HTTPException(
            status_code=400,
            detail=f"Data source '{data_source}' not found",
        )

    # ── Optional session ownership tracking (mirrors chat.py)
    if clerk_user_id:
        try:
            if chat_session_service.get_session(db, session_id, clerk_user_id) is None:
                chat_session_service.create_session(db, session_id, clerk_user_id)
        except Exception as e:
            logger.warning(f"Session tracking failed (non-fatal): {e}")

    try:
        config = {
            "configurable": {
                "thread_id":      session_id,
                "data_source_id": data_source_id,
            }
        }

        try:
            result = _onboarding_agent.invoke(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
            )
        except ValueError as ve:
            # ── Corrupted checkpoint recovery ────────────────────────────────
            # If a previous tool call crashed before its ToolMessage was saved
            # (e.g. server restart mid-tool), LangGraph raises a ValueError about
            # "tool_calls that do not have a corresponding ToolMessage".
            # Fix: inject a synthetic ToolMessage for every dangling call, then retry.
            if "tool_calls that do not have a corresponding ToolMessage" not in str(ve):
                raise
            logger.warning(
                f"[onb:{session_id}] Corrupted checkpoint detected — repairing dangling tool calls"
            )
            from langchain_core.messages import ToolMessage
            try:
                state = _onboarding_agent.get_state(config)
                messages_in_state = state.values.get("messages", []) if state and state.values else []
                repair_messages = []
                for msg in messages_in_state:
                    if getattr(msg, "type", None) == "ai":
                        for tc in (getattr(msg, "tool_calls", None) or []):
                            repair_messages.append(
                                ToolMessage(
                                    content=json.dumps({
                                        "status": "error",
                                        "error": "Tool call interrupted by server restart. Please retry.",
                                    }),
                                    tool_call_id=tc["id"],
                                    name=tc["name"],
                                )
                            )
                if repair_messages:
                    _onboarding_agent.update_state(config, {"messages": repair_messages})
                    logger.info(
                        f"[onb:{session_id}] Injected {len(repair_messages)} recovery ToolMessage(s)"
                    )
            except Exception as repair_err:
                logger.error(f"[onb:{session_id}] Checkpoint repair failed: {repair_err}")
                raise ve

            # Retry after repair
            result = _onboarding_agent.invoke(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
            )

        messages = result.get("messages", [])
        reply = _extract_reply_from_agent_messages(messages)

        # ── Extract tool call log for UI display
        tool_log = []
        for msg in messages:
            msg_type = getattr(msg, "type", None)
            if msg_type == "ai":
                raw_calls = getattr(msg, "tool_calls", None) or []
                for tc in raw_calls:
                    tool_log.append({
                        "type":  "call",
                        "tool":  tc.get("name", ""),
                        "input": tc.get("args", {}),
                        "id":    tc.get("id", ""),
                    })
            elif msg_type == "tool":
                try:
                    import json as _json
                    result_data = _json.loads(msg.content) if isinstance(msg.content, str) else msg.content
                except Exception:
                    result_data = {"raw": str(msg.content)[:300]}
                tool_log.append({
                    "type":         "result",
                    "tool_call_id": getattr(msg, "tool_call_id", ""),
                    "name":         getattr(msg, "name", ""),
                    "result":       result_data,
                })

        # ── Detect if generate_personas ran this turn (pipeline saves to DB)
        icp_data = _get_icp_data_for_session(session_id, data_source_id)
        status = "completed" if icp_data else "onboarding"

        return {
            "session_id": session_id,
            "reply":      reply,
            "timestamp":  datetime.utcnow().isoformat(),
            "status":     status,
            "data":       icp_data if status == "completed" else None,
            "tool_log":   tool_log,
        }

    except Exception as e:
        # Surface known upstream LLM configuration / account issues clearly.
        try:
            from anthropic import BadRequestError, AuthenticationError, PermissionDeniedError

            if isinstance(e, BadRequestError) and "organization has been disabled" in str(e).lower():
                raise HTTPException(
                    status_code=503,
                    detail=(
                        "Upstream LLM is unavailable: Anthropic returned "
                        "\"This organization has been disabled.\" "
                        "Verify `ANTHROPIC_API_KEY` and the Anthropic org status, "
                        "or switch the onboarding model to a working provider."
                    ),
                )

            if isinstance(e, (AuthenticationError, PermissionDeniedError)):
                raise HTTPException(
                    status_code=401,
                    detail=(
                        "Upstream LLM authentication failed. Check `ANTHROPIC_API_KEY` "
                        "and account permissions."
                    ),
                )
        except HTTPException:
            raise
        except Exception:
            # If Anthropic isn't installed or import fails, fall through to generic error.
            pass
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Onboarding chat error: {str(e)}")


# ─────────────────────────────────────────────────────────────
# GET /onboarding-chat/history/{session_id}
# ─────────────────────────────────────────────────────────────

@router.get("/onboarding-chat/history/{session_id}")
async def get_onboarding_chat_history(
    session_id: str,
    clerk_user_id: Optional[str] = Query(default=None),
    data_source: str = Depends(get_data_source_header),
    db: DBSession = Depends(get_db),
) -> Dict[str, Any]:
    """Return conversation history for a session from LangGraph."""
    if not _onboarding_agent:
        return {"session_id": session_id, "status": "onboarding", "messages": []}

    data_source_id = get_data_source_id_by_name(db, data_source)

    try:
        config = {"configurable": {"thread_id": session_id}}
        state  = _onboarding_agent.get_state(config)

        messages: List[Dict] = []
        if state and state.values:
            for msg in state.values.get("messages", []):
                if not hasattr(msg, "type"):
                    continue
                body = _message_text_content(msg)
                if not body:
                    continue
                if msg.type == "human":
                    messages.append({"role": "user", "content": repair_glued_gfm_tables(body)})
                elif msg.type == "ai":
                    messages.append({"role": "assistant", "content": repair_glued_gfm_tables(body)})

        icp_data = _get_icp_data_for_session(session_id, data_source_id) if data_source_id else None
        status   = "completed" if icp_data else ("onboarding" if not messages else "refining")

        return {
            "session_id":    session_id,
            "status":        status,
            "message_count": len(messages),
            "messages":      messages,
            "data":          icp_data,
        }
    except Exception as e:
        logger.error(f"get_onboarding_chat_history error: {e}")
        return {"session_id": session_id, "status": "onboarding", "messages": []}


# ─────────────────────────────────────────────────────────────
# GET /onboarding-chat/sessions
# ─────────────────────────────────────────────────────────────

@router.get("/onboarding-chat/sessions")
async def list_onboarding_sessions(
    clerk_user_id: str = Query(...),
    db: DBSession = Depends(get_db),
) -> Dict[str, Any]:
    """List all onboarding chat sessions for a Clerk user."""
    sessions = chat_session_service.list_user_sessions(db, clerk_user_id)
    return {"clerk_user_id": clerk_user_id, "total": len(sessions), "sessions": sessions}
