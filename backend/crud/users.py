"""
User CRUD operations
Simple functions for database access
"""
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from database import User


def create_user(
    db: Session,
    organization_id: int,
    clerk_user_id: str,
    email: str,
    name: Optional[str] = None,
    role: str = "user"
) -> User:
    """Create a new user"""
    user = User(
        organization_id=organization_id,
        clerk_user_id=clerk_user_id,
        email=email,
        name=name,
        role=role
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    """Get user by ID"""
    return db.query(User).filter(User.id == user_id).first()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Get user by email"""
    return db.query(User).filter(User.email == email).first()


def get_user_by_clerk_id(db: Session, clerk_user_id: str) -> Optional[User]:
    """Get user by Clerk user ID"""
    return db.query(User).filter(User.clerk_user_id == clerk_user_id).first()


def get_users_by_organization(
    db: Session,
    org_id: int,
    is_active: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100
) -> List[User]:
    """Get all users in an organization"""
    query = db.query(User).filter(User.organization_id == org_id)
    
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    
    return query.offset(skip).limit(limit).all()


def update_user(
    db: Session,
    user_id: int,
    name: Optional[str] = None,
    role: Optional[str] = None,
    is_active: Optional[bool] = None
) -> Optional[User]:
    """Update user fields"""
    user = get_user_by_id(db, user_id)
    if not user:
        return None
    
    if name is not None:
        user.name = name
    if role is not None:
        user.role = role
    if is_active is not None:
        user.is_active = is_active
    
    user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(user)
    return user


def deactivate_user(db: Session, user_id: int) -> Optional[User]:
    """Deactivate a user (soft delete)"""
    return update_user(db, user_id, is_active=False)


def activate_user(db: Session, user_id: int) -> Optional[User]:
    """Activate a user"""
    return update_user(db, user_id, is_active=True)


def delete_user(db: Session, user_id: int) -> bool:
    """Permanently delete a user"""
    user = get_user_by_id(db, user_id)
    if not user:
        return False
    
    db.delete(user)
    db.commit()
    return True
