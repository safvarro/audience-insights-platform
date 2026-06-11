"""
Chat Session CRUD operations
Plain SQLAlchemy query functions for the chat_sessions table.
"""
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from database import ChatSession


def create_chat_session(db: Session, session_id: str, clerk_user_id: str) -> ChatSession:
    """Create a new chat session record."""
    chat_session = ChatSession(
        session_id=session_id,
        clerk_user_id=clerk_user_id,
    )
    db.add(chat_session)
    db.commit()
    db.refresh(chat_session)
    return chat_session


def get_chat_session(db: Session, session_id: str, clerk_user_id: str) -> Optional[ChatSession]:
    """Get a chat session by session_id AND clerk_user_id. Returns None if not found or ownership mismatch."""
    return (
        db.query(ChatSession)
        .filter(ChatSession.session_id == session_id, ChatSession.clerk_user_id == clerk_user_id)
        .first()
    )


def get_chat_sessions_by_clerk_user_id(db: Session, clerk_user_id: str) -> List[ChatSession]:
    """Get all chat sessions for a user, ordered by most recently updated first."""
    return (
        db.query(ChatSession)
        .filter(ChatSession.clerk_user_id == clerk_user_id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )


def update_chat_session_title(db: Session, session_id: str, clerk_user_id: str, title: str) -> Optional[ChatSession]:
    """Update the title of a chat session. Requires both session_id and clerk_user_id."""
    chat_session = get_chat_session(db, session_id, clerk_user_id)
    if not chat_session:
        return None
    chat_session.title = title
    chat_session.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(chat_session)
    return chat_session


def delete_chat_session(db: Session, session_id: str, clerk_user_id: str) -> bool:
    """Delete a chat session if it belongs to the given user. Returns True if deleted."""
    chat_session = get_chat_session(db, session_id, clerk_user_id)
    if not chat_session:
        return False
    db.delete(chat_session)
    db.commit()
    return True
