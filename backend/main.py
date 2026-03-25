"""
FastAPI Main Application Entry Point
Centralized setup with route imports
"""
from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

import logging
import sys
import time
from pathlib import Path
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional, Any

import asyncio
import re

from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from slack_sdk import WebClient
from slack_sdk.signature import SignatureVerifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger(__name__)

# Import route modules
from routes import (
    icp_router,
    leads_router,
    pipeline_router,
    analytics_router,
    admin_router,
    chat_router,
    slack_router,
    onboarding_chat_router,
)
from routes import chat, slack, onboarding_chat
from routes.auth import router as auth_router
from routes.dependencies import verify_jwt_token
from core.config import SKIP_AUTH
from database import Base, engine
from fastapi import Depends

# Global variable for persistent chat agent and Slack clients
chat_agent = None
slack_client = None
signature_verifier = None


async def _cleanup_expired_csv_files():
    """
    Background task: delete CSV exports older than 10 minutes from /tmp/exports/.
    Runs every 5 minutes. The agent embeds timestamped filenames like
    'leads_export_20260315_143022.csv' so we can parse the creation time from the name.
    """
    while True:
        try:
            await asyncio.sleep(300)  # every 5 minutes
            export_dir = Path("/tmp/exports")
            if not export_dir.exists():
                continue
            current_time = datetime.now()
            deleted = 0
            for file_path in export_dir.glob("*.csv"):
                # Try to parse timestamp from filename suffix _YYYYMMDD_HHMMSS.csv
                match = re.search(r'_(\d{8}_\d{6})\.csv$', file_path.name)
                if match:
                    try:
                        file_time = datetime.strptime(match.group(1), "%Y%m%d_%H%M%S")
                        age_minutes = (current_time - file_time).total_seconds() / 60
                        if age_minutes > 10:
                            file_path.unlink()
                            deleted += 1
                    except ValueError:
                        pass  # filename timestamp not parseable — leave it alone
            if deleted:
                logger.info(f"CSV cleanup: removed {deleted} expired export file(s)")

            # Also purge expired masked-URL tokens (External S3 presigned URL masker).
            try:
                from src.react_agent import url_masker
                evicted = url_masker.purge_expired()
                if evicted:
                    logger.info(f"URL masker cleanup: evicted {evicted} expired token(s)")
            except Exception as exc:
                logger.warning(f"URL masker purge error: {exc}")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(f"CSV cleanup error (will retry in 60s): {exc}")
            await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler - startup and shutdown events
    """
    global chat_agent, slack_client, signature_verifier

    # Ensure all tables exist (creates any missing tables like pipeline_runs)
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified/created")
    except Exception as e:
        logger.error(f"Failed to create database tables: {e}")

    slack_bot_token = os.getenv("SLACK_BOT_TOKEN")
    slack_signing_secret = os.getenv("SLACK_SIGNING_SECRET")

    # Ensure /tmp/exports directory exists for CSV downloads
    Path("/tmp/exports").mkdir(parents=True, exist_ok=True)

    # Initialize persistent chat agent
    try:
        from src.react_agent.graph import create_graph_with_persistence
        database_url = os.getenv("DATABASE_URL")
        if database_url:
            chat_agent = await create_graph_with_persistence(database_url)
            # Set chat agent in route modules
            chat.set_chat_agent(chat_agent)
            logger.info("Persistent chat agent initialized")
        else:
            logger.warning("DATABASE_URL not found - chat will not persist")
    except Exception as e:
        logger.error(f"Failed to initialize persistent chat: {e}")

    # Initialize onboarding agent (create_react_agent — mirrors chat agent)
    try:
        database_url = os.getenv("DATABASE_URL")
        if database_url:
            import psycopg
            from langgraph.checkpoint.postgres import PostgresSaver
            from services.onboarding_service import create_onboarding_agent

            _pg_conn_onb = psycopg.connect(database_url, autocommit=True)
            _onboarding_checkpointer = PostgresSaver(_pg_conn_onb)
            _onboarding_checkpointer.setup()

            _onboarding_agent = create_onboarding_agent(_onboarding_checkpointer)
            onboarding_chat.set_onboarding_agent(_onboarding_agent)
            logger.info("Onboarding agent initialized (create_react_agent / gpt-5)")
        else:
            logger.warning("DATABASE_URL not found - onboarding agent will not persist")
    except Exception as e:
        logger.error(f"Failed to initialize onboarding agent: {e}")

    # Initialize Slack clients
    try:
        if slack_bot_token and slack_signing_secret:
            slack_client = WebClient(token=slack_bot_token)
            signature_verifier = SignatureVerifier(slack_signing_secret)
            # Set Slack clients in route module
            slack.set_slack_clients(slack_client, signature_verifier, chat_agent)
            logger.info("Slack clients initialized")
        else:
            logger.warning("Slack credentials not found")
    except Exception as e:
        logger.error(f"Failed to initialize Slack clients: {e}")

    # Start background CSV cleanup task (deletes exports older than 10 min every 5 min)
    cleanup_task = asyncio.create_task(_cleanup_expired_csv_files())
    logger.info("Background CSV cleanup task started")

    yield

    # Shutdown: cancel background cleanup task
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass
    logger.info("Shutting down...")


# Create FastAPI application
app = FastAPI(
    title="ICP Generator API",
    description="API for generating and managing Ideal Customer Personas",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Validation error handler ────────────────────────────────────────────────
# FastAPI's default 422 handler echoes the submitted `input` back to the
# client. For endpoints like /api/auth/token that means a mis-shaped payload
# leaks the user's raw password in the error response. Strip `input` (and
# Pydantic's internal `ctx`) from every validation error before returning.
@app.exception_handler(RequestValidationError)
async def sanitized_validation_handler(request: Request, exc: RequestValidationError):
    safe_errors = [
        {k: v for k, v in err.items() if k not in ("input", "ctx")}
        for err in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": safe_errors})


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all HTTP requests with timing"""
    start_time = time.time()
    logger.info(f"-> {request.method} {request.url.path}")
    try:
        response = await call_next(request)
        duration = time.time() - start_time
        logger.info(f"<- {request.method} {request.url.path} | {response.status_code} | {duration:.2f}s")
        return response
    except Exception as e:
        duration = time.time() - start_time
        logger.error(f"<- {request.method} {request.url.path} | ERROR | {duration:.2f}s | {str(e)}")
        raise


# ── Auth router (public — no JWT required to get a token) ──────────────────
app.include_router(auth_router, prefix="/api", tags=["Auth"])

# ── Protected API routers — JWT Bearer token required on every request ──────
# JWT dependency is applied here at the router level so individual route
# handlers need no changes. The Slack router is excluded because it uses
# Slack's own HMAC signature verification instead of JWT.
JWT_DEP = [Depends(verify_jwt_token)]

app.include_router(icp_router,      prefix="/api",       tags=["ICP & Personas"],      dependencies=JWT_DEP)
app.include_router(leads_router,    prefix="/api",       tags=["Leads & Prospects"],   dependencies=JWT_DEP)
app.include_router(pipeline_router, prefix="/api",       tags=["Pipeline Automation"], dependencies=JWT_DEP)
app.include_router(analytics_router,prefix="/api",       tags=["Analytics & Trends"],  dependencies=JWT_DEP)
app.include_router(admin_router,    prefix="/api/admin", tags=["Admin"],               dependencies=JWT_DEP)
app.include_router(chat_router,     prefix="/api",       tags=["AI Chat"],             dependencies=JWT_DEP)
app.include_router(onboarding_chat_router, prefix="/api", tags=["Onboarding Chat"],    dependencies=JWT_DEP)
app.include_router(slack_router,    prefix="",           tags=["Slack Integration"])   # /slack/events — uses Slack HMAC, not JWT


# Root endpoints
@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "message": "ICP Generator API",
        "version": "1.0.0",
        "endpoints": {
            "docs": "/docs",
            "onboarding": "/onboarding",
            "chat": "/chat/{session_id}",
            "icp": "GET /api/icp",
            "personas": "GET /api/personas",
            "prospects": "GET /api/prospects",
            "pipeline": "POST /api/automation/run_pipeline",
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}


@app.get("/onboarding", response_class=HTMLResponse)
async def serve_onboarding():
    """
    Platform-admin onboarding tool.

    Interactive multi-step HTML page that lets a platform admin provision a new
    client (Organization + Owner User + Data Source) in a single form submission.
    After provisioning the page shows the ready-to-use 'Data-Source: <name>' header.

    This page is for internal use only — regular users authenticate via Clerk and
    are resolved through POST /api/auth/me.
    """
    html_path = Path("templates/onboarding.html")
    if not html_path.exists():
        return HTMLResponse(
            "<html><body><h1>Onboarding template not found</h1></body></html>",
            status_code=404
        )
    with open(html_path) as f:
        html_content = f.read()
        html_content = html_content.replace("{{SKIP_AUTH}}", "true" if SKIP_AUTH else "false")
        return HTMLResponse(content=html_content)


@app.get("/onboarding-chat", response_class=HTMLResponse)
async def serve_onboarding_chat():
    """
    Serve the Audience Builder onboarding chat interface.

    Dark-themed chat UI that walks users through ICP onboarding questions,
    then runs the full audience generation pipeline. Features:
      - Data source selector (top-right)
      - New Chat button to start a fresh session
      - Live status badge (Onboarding → Completed)
      - Completion card with persona chips and ICP summary
    """
    html_path = Path("templates/onboarding_chat.html")
    if not html_path.exists():
        return HTMLResponse(
            "<html><body><h1>Onboarding Chat template not found</h1></body></html>",
            status_code=404
        )
    with open(html_path) as f:
        html_content = f.read()
        html_content = html_content.replace("{{SKIP_AUTH}}", "true" if SKIP_AUTH else "false")
        return HTMLResponse(content=html_content)


# @app.get("/chat/{session_id}", response_class=HTMLResponse)
# async def serve_chat_interface_direct(session_id: str):
#     """
#     Serve the chat HTML interface at the legacy path /chat/{session_id}.

#     The chat router is mounted under /api, which makes the router's own
#     /chat/{session_id} handler resolve to /api/chat/{session_id}.
#     This handler preserves the original URL so existing links keep working.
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


@app.get("/api/dl/{token}")
async def masked_download_redirect(token: str):
    """
    Public (no-auth) redirect endpoint for masked External/S3 download URLs.

    The chat agent never leaks the real External S3 presigned URL into the conversation.
    Instead it emits a branded-looking markdown link whose href is this endpoint
    with an opaque short-lived token. On click we look the token up in the in-memory
    TTL cache (`src/react_agent/url_masker.py`) and 307-redirect the browser to
    the real presigned URL so the file downloads transparently.

    Why no auth:
        - The chat reply the user already received is the authorization — anyone
          who can read the chat can already download the file.
        - Tokens are short-lived (~55 min, < presigned URL lifetime) and opaque.
        - Adding JWT here would break the plain `<a href>` click flow in the chat UI.
    """
    from src.react_agent import url_masker

    url = url_masker.resolve(token)
    if not url:
        return PlainTextResponse(
            "This download link has expired. Please request the audience again.",
            status_code=404,
        )
    # 307 preserves method + avoids browser caching the redirect target.
    return RedirectResponse(url, status_code=307)


@app.get("/api/download-export/{filename}")
async def download_csv_export(filename: str):
    """
    Download a CSV export file generated by the AI chat agent.

    Files are stored in /tmp/exports/ with timestamped names like:
        leads_export_20260315_143022.csv

    Security:
        - Rejects any filename containing '..' (path traversal guard)
        - Validates the resolved path stays inside /tmp/exports/

    The background cleanup task (_cleanup_expired_csv_files) automatically
    removes files older than 10 minutes, so links may expire.
    """
    # Path-traversal guard: filename must not escape /tmp/exports/
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    file_path = Path("/tmp/exports") / filename

    # Ensure the resolved path is still inside /tmp/exports/
    try:
        file_path.resolve().relative_to(Path("/tmp/exports").resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Export file '{filename}' not found or has expired (files expire after 10 minutes)."
        )

    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache, no-store, must-revalidate",
        }
    )


if __name__ == "__main__":
    import uvicorn
    logger.info("Starting ICP Generator API server...")
    logger.info("Onboarding tool: http://localhost:8000/onboarding")
    logger.info("API docs at: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)
