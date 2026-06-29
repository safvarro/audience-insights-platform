"""
Slack Routes
Slack integration endpoints — fully ported from old api_server.py
Includes: SLACK_DATA_SOURCE global, base_url passing, CSV upload, config endpoints
"""
from fastapi import APIRouter, HTTPException, Request, Depends
from pydantic import BaseModel
from pathlib import Path
from typing import Dict, Any
import threading
import asyncio
import re
import os
import logging

from core.config import LANGGRAPH_RECURSION_LIMIT, SLACK_DATA_SOURCE
from core.processing import sanitize_slack_message  # shared utility — no duplication
from routes.dependencies import verify_jwt_token

logger = logging.getLogger(__name__)

router = APIRouter()

# Global Slack clients — initialized in main.py lifespan via set_slack_clients()
slack_client = None
signature_verifier = None
chat_agent = None


def set_slack_clients(client, verifier, agent):
    """Register the Slack WebClient, SignatureVerifier, and chat agent at startup."""
    global slack_client, signature_verifier, chat_agent
    slack_client = client
    signature_verifier = verifier
    chat_agent = agent


def process_slack_event_async(event: Dict, event_type: str, base_url: str = ""):
    """
    Process a Slack event in a background thread so the endpoint returns immediately.

    Args:
        event: Slack event dict (from the Events API payload)
        event_type: 'app_mention' or 'message'
        base_url: Full server base URL (e.g. 'https://myapp.railway.app').
                  Passed to the agent so CSV download links are fully qualified.
    """
    global chat_agent, slack_client, SLACK_DATA_SOURCE

    try:
        channel = event["channel"]
        user = event["user"]
        text = event.get("text", "")
        thread_ts = event.get("thread_ts") or event.get("ts")

        # Strip bot mention tokens like <@U12345>
        clean_text = re.sub(r'<@[A-Z0-9]+>', '', text).strip()

        if not clean_text:
            return

        from services.onboarding_service import START_TEXT_V2, is_simple_greeting

        if is_simple_greeting(clean_text):
            sanitized_reply = sanitize_slack_message(START_TEXT_V2)
            slack_client.chat_postMessage(
                channel=channel,
                thread_ts=thread_ts,
                text=f"<@{user}> {sanitized_reply}",
            )
            return

        if not chat_agent:
            return

        config = {
            "recursion_limit": LANGGRAPH_RECURSION_LIMIT,
            "configurable": {
                "thread_id": thread_ts,
                "data_source": SLACK_DATA_SOURCE,
                "base_url": base_url,
            },
        }

        # Run the async graph from this background (sync) thread. Each thread
        # gets its own event loop via asyncio.run.
        result = asyncio.run(
            chat_agent.ainvoke(
                {"messages": [{"role": "user", "content": clean_text}]},
                config=config,
            )
        )

        reply = result["messages"][-1].content
        sanitized_reply = sanitize_slack_message(reply)

        # Upload any CSV exports the agent produced directly to Slack.
        # The agent may include /api/download-export/filename.csv in its reply;
        # we detect those filenames and upload the actual file to the Slack thread.
        csv_url_pattern = re.compile(r'/api/download-export/([\w\-\.]+\.csv)', re.IGNORECASE)
        for csv_filename in csv_url_pattern.findall(reply):
            file_path = Path(f"/tmp/exports/{csv_filename}")
            if file_path.exists():
                try:
                    slack_client.files_upload_v2(
                        channel=channel,
                        file=str(file_path),
                        filename=csv_filename,
                        title=csv_filename,
                        thread_ts=thread_ts,
                    )
                    logger.info(f"Uploaded CSV to Slack: {csv_filename}")
                except Exception as upload_err:
                    logger.error(f"Slack CSV upload error for '{csv_filename}': {upload_err}")

        slack_client.chat_postMessage(
            channel=channel,
            thread_ts=thread_ts,
            text=f"<@{user}> {sanitized_reply}",
        )

    except Exception as e:
        logger.error(f"Slack event processing error: {e}")


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/slack/events")
async def slack_events(request: Request) -> Dict[str, Any]:
    """
    Handle incoming Slack events (app mentions, direct messages).

    Supports:
    - App mentions (@bot)
    - Direct messages (channel_type == 'im')
    - URL verification challenge (one-time Slack setup handshake)
    """
    global signature_verifier

    if not signature_verifier:
        raise HTTPException(status_code=503, detail="Slack not configured")

    body = await request.body()
    if not signature_verifier.is_valid_request(body, request.headers):
        raise HTTPException(status_code=403, detail="Invalid Slack signature")

    data = await request.json()

    # One-time URL verification handshake required by Slack
    if "challenge" in data:
        return {"challenge": data["challenge"]}

    event = data.get("event", {})
    event_type = event.get("type")

    # Ignore bot messages to prevent reply loops
    if event.get("bot_id") or event.get("subtype") == "bot_message":
        return {"status": "ok"}

    if event_type == "app_mention" or (
        event_type == "message" and event.get("channel_type") == "im"
    ):
        base_url = str(request.base_url).rstrip("/")
        threading.Thread(
            target=process_slack_event_async,
            args=(event.copy(), event_type, base_url),
            daemon=True,
        ).start()

    return {"status": "ok"}


@router.post("/slack/interactions")
async def slack_interactions(request: Request) -> Dict[str, Any]:
    """
    Handle Slack interactive components (buttons, menus, modal submissions).
    """
    global signature_verifier

    if not signature_verifier:
        raise HTTPException(status_code=503, detail="Slack not configured")

    body = await request.body()
    if not signature_verifier.is_valid_request(body, request.headers):
        raise HTTPException(status_code=403, detail="Invalid Slack signature")

    import json
    from urllib.parse import parse_qs

    parsed_body = parse_qs(body.decode())
    payload = json.loads(parsed_body.get("payload", ["{}"])[0])
    interaction_type = payload.get("type")

    if interaction_type == "block_actions":
        pass  # Handle button clicks / menu selections
    elif interaction_type == "view_submission":
        pass  # Handle modal submissions

    return {"status": "ok"}


# ── Slack Config Endpoints ────────────────────────────────────────────────────

class SlackDatasourceUpdate(BaseModel):
    data_source: str


@router.get("/slack/config/datasource")
async def get_slack_datasource(_user=Depends(verify_jwt_token)):
    """
    Get the current data source the Slack AI chat agent is reading from.

    Auth required (JWT Bearer token or SKIP_AUTH=true in dev).
    The value persists in memory and resets to SLACK_DATA_SOURCE env var on restart.
    """
    return {
        "data_source": SLACK_DATA_SOURCE,
        "env_default": os.getenv("SLACK_DATA_SOURCE", "test-1"),
        "message": f"Slack AI chat is currently using data source: '{SLACK_DATA_SOURCE}'",
    }


@router.post("/slack/config/datasource")
async def set_slack_datasource(body: SlackDatasourceUpdate, _user=Depends(verify_jwt_token)):
    """
    Change the data source the Slack AI chat agent reads from.

    Auth required. All future Slack messages will use this data source until
    changed again or the server restarts (which resets it to the env var default).

    Request body:
    {
        "data_source": "zoom-info"
    }
    """
    global SLACK_DATA_SOURCE

    if not body.data_source or not body.data_source.strip():
        raise HTTPException(status_code=400, detail="data_source must be a non-empty string.")

    previous = SLACK_DATA_SOURCE
    SLACK_DATA_SOURCE = body.data_source.strip()
    logger.info(f"Slack datasource changed: '{previous}' → '{SLACK_DATA_SOURCE}'")

    return {
        "previous_data_source": previous,
        "data_source": SLACK_DATA_SOURCE,
        "message": f"Slack AI chat datasource updated to '{SLACK_DATA_SOURCE}'",
    }
