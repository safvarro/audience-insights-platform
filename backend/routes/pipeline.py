"""
Pipeline Routes — Background Execution
API endpoints for pipeline automation with async background processing.

POST /automation/run_pipeline      — fire-and-forget (HTTP 202), returns run_id
GET  /automation/pipeline_runs     — list runs for a data source
GET  /automation/pipeline_runs/{id}— poll status / progress of a single run
GET  /automation/pipeline_runs/{id}/stream — SSE real-time progress stream

Status lifecycle: pending → in_progress → complete / failed / cancelled
"""
import asyncio
import json
import logging
import traceback
import uuid
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from io import StringIO
from sqlalchemy.orm import Session

from database import get_db, SessionLocal
from routes.dependencies import get_data_source_header
from services import pipeline_service
from core import discover_columns_with_llm
from crud.data_sources import get_data_source_id_by_name
from crud.pipeline_runs import (
    TERMINAL_STATUSES,
    create_pipeline_run,
    get_pipeline_run,
    list_pipeline_runs,
    pipeline_run_to_dict,
    mark_failed,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Pipeline Automation"])


# ─────────────────────────────────────────────────────────────────────────────
# Background task runner
# ─────────────────────────────────────────────────────────────────────────────

async def _run_pipeline_background(
    csv_data: pd.DataFrame,
    schema: dict,
    data_source: str,
    pipeline_run_id: str,
):
    """
    Execute the full pipeline in the background with its own DB session.

    This runs as an ``asyncio.create_task`` — completely decoupled from
    the original HTTP request. A fresh SQLAlchemy session is created and
    closed here so there is no cross-contamination between concurrent
    pipeline runs.
    """
    db = SessionLocal()
    try:
        await pipeline_service.run_full_pipeline(
            db=db,
            csv_data=csv_data,
            schema=schema,
            data_source=data_source,
            pipeline_run_id=pipeline_run_id,
        )
    except Exception as exc:
        logger.error(f"[pipeline-bg] {pipeline_run_id} CRASHED: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        try:
            mark_failed(
                db, pipeline_run_id,
                error_message=f"{type(exc).__name__}: {exc}",
                error_step="run_full_pipeline",
            )
        except Exception:
            pass
    finally:
        db.close()


# ─────────────────────────────────────────────────────────────────────────────
# POST — Submit pipeline (fire-and-forget)
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/automation/run_pipeline", status_code=202)
async def run_pipeline(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
):
    """
    Submit a CSV for full ICP analysis. Returns **immediately** with a
    ``pipeline_run_id`` (HTTP 202 Accepted). The heavy processing runs in
    the background.

    Poll progress:   GET /api/automation/pipeline_runs/{pipeline_run_id}
    Stream progress: GET /api/automation/pipeline_runs/{pipeline_run_id}/stream
    """
    if not file.filename or not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")

    # ── Quick validation: data source must exist ──────────────────────────
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        raise HTTPException(
            status_code=404,
            detail=f"Data source '{data_source}' not found. Create via POST /api/admin/data-sources first.",
        )

    # ── Parse CSV + discover schema (fast ~1-3s — OK to block) ────────────
    try:
        content = await file.read()
        df = pd.read_csv(StringIO(content.decode('latin1')))
        schema = discover_columns_with_llm(df)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail={"error": str(e), "error_type": type(e).__name__, "step": "csv_parse"},
        )

    # ── Create PipelineRun row (visible to polling immediately) ───────────
    run_id = str(uuid.uuid4())
    create_pipeline_run(
        db,
        run_id=run_id,
        data_source_id=data_source_id,
        filename=file.filename,
        total_input_rows=len(df),
        detected_schema=schema,
    )

    # ── Fire background task ──────────────────────────────────────────────
    asyncio.create_task(
        _run_pipeline_background(
            csv_data=df,
            schema=schema,
            data_source=data_source,
            pipeline_run_id=run_id,
        )
    )

    logger.info(f"[pipeline] Submitted run {run_id} ({len(df)} rows, source={data_source})")

    return {
        "pipeline_run_id": run_id,
        "status": "pending",
        "message": "Pipeline accepted. Poll GET /api/automation/pipeline_runs/{pipeline_run_id} for progress.",
        "data_source": data_source,
        "filename": file.filename,
        "total_input_rows": len(df),
    }


# ─────────────────────────────────────────────────────────────────────────────
# GET — Poll single run status
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/automation/pipeline_runs/{run_id}")
async def get_pipeline_run_status(
    run_id: str,
    db: Session = Depends(get_db),
):
    """
    Get the current status of a pipeline run.

    Returns status, progress percentage, current step, and (when finished)
    full results or error details.
    """
    run = get_pipeline_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Pipeline run '{run_id}' not found.")
    return pipeline_run_to_dict(run)


# ─────────────────────────────────────────────────────────────────────────────
# GET — List runs for a data source
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/automation/pipeline_runs")
async def list_runs(
    db: Session = Depends(get_db),
    data_source: str = Depends(get_data_source_header),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """
    List pipeline runs for the current data source, newest first.
    Useful for building a "Pipeline History" page on the frontend.
    """
    data_source_id = get_data_source_id_by_name(db, data_source)
    if not data_source_id:
        raise HTTPException(status_code=404, detail=f"Data source '{data_source}' not found.")

    runs = list_pipeline_runs(db, data_source_id, limit=limit, offset=offset)
    return {
        "runs": [pipeline_run_to_dict(r) for r in runs],
        "data_source": data_source,
        "limit": limit,
        "offset": offset,
    }


# ─────────────────────────────────────────────────────────────────────────────
# GET — SSE stream for real-time progress
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/automation/pipeline_runs/{run_id}/stream")
async def stream_pipeline_progress(
    run_id: str,
    db: Session = Depends(get_db),
):
    """
    Server-Sent Events (SSE) stream for real-time pipeline progress.

    Usage (JavaScript):
        const es = new EventSource('/api/automation/pipeline_runs/{id}/stream');
        es.onmessage = (e) => { const data = JSON.parse(e.data); ... };

    The stream emits a JSON event every ~2 seconds until the pipeline
    reaches a terminal status (complete / failed), then closes.
    """
    # Verify run exists before opening the stream
    run = get_pipeline_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Pipeline run '{run_id}' not found.")

    async def _event_generator():
        """Poll the DB and yield SSE events until the run finishes."""
        # Use a fresh session so the long-lived stream doesn't hold the
        # request-scoped session open.
        stream_db = SessionLocal()
        try:
            while True:
                stream_db.expire_all()  # force fresh read from DB
                current = get_pipeline_run(stream_db, run_id)
                if not current:
                    yield f"data: {json.dumps({'error': 'run_not_found'})}\n\n"
                    break

                payload = {
                    "pipeline_run_id": current.id,
                    "status": current.status,
                    "current_step": current.current_step,
                    "progress_pct": current.progress_pct,
                }
                # Include results/errors on terminal events
                if current.status in TERMINAL_STATUSES:
                    payload["segments_processed"] = current.segments_processed
                    payload["total_personas_generated"] = current.total_personas_generated
                    payload["error_message"] = current.error_message
                    payload["error_step"] = current.error_step

                yield f"data: {json.dumps(payload)}\n\n"

                if current.status in TERMINAL_STATUSES:
                    break

                await asyncio.sleep(2)
        finally:
            stream_db.close()

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # disable Nginx buffering
        },
    )
