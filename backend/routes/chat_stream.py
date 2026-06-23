"""
Chat Stream Routes

Backend-only SSE endpoint that streams model tokens as they are generated and
reports TTFT (time-to-first-token).
"""

import asyncio
import json
import logging
import os
import time
from typing import Any, AsyncIterator, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

router = APIRouter()


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str


class ChatStreamRequest(BaseModel):
    messages: List[ChatMessage] = Field(..., min_length=1)
    model: str = Field(default_factory=lambda: os.getenv("OPENAI_CHAT_STREAM_MODEL", "gpt-5.4"))
    temperature: float = 0.7


def _sse_event(event: str, payload: Dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def _first_content_chunk(
    stream: AsyncIterator[Any],
) -> tuple[Optional[str], AsyncIterator[Any]]:
    """
    Consume the OpenAI stream until we see the first non-empty content token.
    Returns that token (or None if the stream ends without content) and the
    original iterator (already advanced).
    """
    async for chunk in stream:
        try:
            token = chunk.choices[0].delta.content  # type: ignore[attr-defined]
        except Exception:
            token = None
        if token:
            return token, stream
    return None, stream


@router.post("/chat-stream")
async def chat_stream(req: Request, body: ChatStreamRequest):
    """
    Streams tokens via SSE:
      - event: ttft  (sent once, first)
      - event: token (repeated)
      - event: done  (sent once, last)
      - event: error (on failures)

    Also sets `X-TTFT-MS` response header.
    """
    request_start = time.perf_counter()

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY is not set.")

    client = AsyncOpenAI(api_key=api_key)

    timeout_s = float(os.getenv("CHAT_STREAM_TIMEOUT_S", "30"))

    # Create the upstream stream and prefetch the first real content token so we can
    # compute TTFT and set headers before the response body begins.
    try:
        async with asyncio.timeout(timeout_s):
            stream = await client.chat.completions.create(
                model=body.model,
                messages=[m.model_dump() for m in body.messages],
                temperature=body.temperature,
                stream=True,
            )
            first_token, stream = await _first_content_chunk(stream)
    except TimeoutError:
        raise HTTPException(status_code=504, detail="Upstream AI request timed out.")
    except Exception as exc:
        logger.exception("Failed to start OpenAI stream")
        raise HTTPException(status_code=502, detail=f"Upstream AI request failed: {exc}")

    if first_token is None:
        raise HTTPException(status_code=502, detail="Upstream AI stream ended without content.")

    ttft_ms = int((time.perf_counter() - request_start) * 1000)

    async def event_generator():
        # If the client disconnected while we were waiting for the first token, stop.
        if await req.is_disconnected():
            return

        # TTFT first (also duplicated in header)
        yield _sse_event("ttft", {"ttft_ms": ttft_ms})

        # First token we already fetched
        yield _sse_event("token", {"token": first_token})

        try:
            async with asyncio.timeout(timeout_s):
                async for chunk in stream:
                    if await req.is_disconnected():
                        return
                    try:
                        token = chunk.choices[0].delta.content  # type: ignore[attr-defined]
                    except Exception:
                        token = None
                    if token:
                        yield _sse_event("token", {"token": token})
        except TimeoutError:
            yield _sse_event("error", {"message": "Stream timed out."})
            return
        except Exception as exc:
            logger.exception("Streaming error")
            yield _sse_event("error", {"message": "Streaming failed.", "detail": str(exc)})
            return

        yield _sse_event("done", {})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-TTFT-MS": str(ttft_ms),
        },
    )

