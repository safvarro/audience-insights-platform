"""
Chat Session Service
Business logic for chat session management and LLM title generation.
"""
import logging
import os
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from crud import chat_sessions

logger = logging.getLogger(__name__)


def _serialize_session(session) -> Dict[str, Any]:
    """Serialize a ChatSession ORM object to a plain dict."""
    return {
        "id": session.id,
        "session_id": session.session_id,
        "title": session.title,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "updated_at": session.updated_at.isoformat() if session.updated_at else None,
    }


def create_session(db: Session, session_id: str, clerk_user_id: str) -> Dict[str, Any]:
    """Create a new chat session linked to a Clerk user."""
    session = chat_sessions.create_chat_session(db, session_id, clerk_user_id)
    return _serialize_session(session)


def list_user_sessions(db: Session, clerk_user_id: str) -> List[Dict[str, Any]]:
    """List all chat sessions for a user, ordered by most recent first."""
    sessions = chat_sessions.get_chat_sessions_by_clerk_user_id(db, clerk_user_id)
    return [_serialize_session(s) for s in sessions]


def get_session(db: Session, session_id: str, clerk_user_id: str) -> Optional[Dict[str, Any]]:
    """Get a specific session if it belongs to the user. Returns None otherwise."""
    session = chat_sessions.get_chat_session(db, session_id, clerk_user_id)
    return _serialize_session(session) if session else None


def generate_and_save_title(db: Session, session_id: str, clerk_user_id: str, user_message: str, agent_reply: str) -> None:
    """Generate a short title via LLM and save it to the session."""
    try:
        from langchain.chat_models import init_chat_model

        title_model = os.getenv("OPENAI_TITLE_MODEL", "gpt-4.1-mini")
        model = init_chat_model(title_model, model_provider="openai")
        prompt = (
            "Generate a short title (max 6 words) for this conversation. "
            "Reply with ONLY the title, no quotes, no punctuation at the end.\n\n"
            f"User: {user_message}\n"
            f"Assistant: {agent_reply[:500]}"
        )
        response = model.invoke([{"role": "user", "content": prompt}])
        title = response.content.strip()[:500]
        if title:
            chat_sessions.update_chat_session_title(db, session_id, clerk_user_id, title)
    except Exception as e:
        logger.warning(f"Failed to generate title for session '{session_id}': {e}")


def rename_session(db: Session, session_id: str, clerk_user_id: str, title: str) -> Optional[Dict[str, Any]]:
    """Rename a chat session. Returns the updated session dict, or None if not found."""
    session = chat_sessions.update_chat_session_title(db, session_id, clerk_user_id, title)
    return _serialize_session(session) if session else None


def delete_session(db: Session, session_id: str, clerk_user_id: str) -> bool:
    """Delete a chat session. Returns True if deleted, False if not found."""
    return chat_sessions.delete_chat_session(db, session_id, clerk_user_id)
