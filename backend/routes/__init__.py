"""
Routes Package
Exports all API routers.

Auth: JWT Bearer token authentication (see routes/auth.py).
      Clerk manages user authentication on the frontend.
"""
from routes.auth import router as auth_router
from routes.icp import router as icp_router
from routes.leads import router as leads_router
from routes.pipeline import router as pipeline_router
from routes.analytics import router as analytics_router
from routes.admin import router as admin_router
from routes.chat import router as chat_router
from routes.slack import router as slack_router
from routes.onboarding_chat import router as onboarding_chat_router

__all__ = [
    "auth_router",
    "icp_router",
    "leads_router",
    "pipeline_router",
    "analytics_router",
    "admin_router",
    "chat_router",
    "slack_router",
    "onboarding_chat_router",
]
