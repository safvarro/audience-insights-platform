"""
CRUD operations for pipeline_runs table.

Provides create / update / get / list helpers used by the pipeline service
(background task) and the pipeline routes (status polling + SSE).

Status lifecycle: pending → in_progress → complete / failed / cancelled
"""
from datetime import datetime
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session

from database import PipelineRun

# Statuses that must not be overwritten once reached
TERMINAL_STATUSES = {"complete", "failed", "cancelled"}


def is_terminal_status(db: Session, run_id: str) -> bool:
    """Return True if the run already has a terminal status."""
    run = db.query(PipelineRun.status).filter(PipelineRun.id == run_id).first()
    return run is not None and run.status in TERMINAL_STATUSES


# ─── Create ───────────────────────────────────────────────────────────────────

def create_pipeline_run(
    db: Session,
    *,
    run_id: str,
    data_source_id: int,
    filename: Optional[str] = None,
    total_input_rows: Optional[int] = None,
    detected_schema: Optional[dict] = None,
    triggered_by: Optional[str] = None,
) -> PipelineRun:
    """Insert a new pipeline_run row with status='pending'."""
    run = PipelineRun(
        id=run_id,
        data_source_id=data_source_id,
        status="pending",
        current_step="Queued",
        progress_pct=0.0,
        filename=filename,
        total_input_rows=total_input_rows,
        detected_schema=detected_schema,
        triggered_by=triggered_by,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


# ─── Update helpers ───────────────────────────────────────────────────────────

def update_progress(
    db: Session,
    run_id: str,
    *,
    status: Optional[str] = None,
    current_step: Optional[str] = None,
    progress_pct: Optional[float] = None,
) -> None:
    """Update status / step / progress percentage (lightweight — used frequently).

    Guards against overwriting a terminal status (complete / failed / cancelled)
    with a non-terminal one — prevents race conditions where a slow worker tries
    to push in_progress after the run already finished.
    """
    # If a terminal status has already been written, don't regress it.
    if status is not None and status not in TERMINAL_STATUSES:
        if is_terminal_status(db, run_id):
            return

    updates: Dict[str, Any] = {}
    if status is not None:
        updates[PipelineRun.status] = status
    if current_step is not None:
        updates[PipelineRun.current_step] = current_step
    if progress_pct is not None:
        updates[PipelineRun.progress_pct] = progress_pct
    # Auto-set started_at on first in_progress transition
    if status == "in_progress":
        updates[PipelineRun.started_at] = datetime.utcnow()
    if updates:
        db.query(PipelineRun).filter(PipelineRun.id == run_id).update(updates, synchronize_session=False)
        db.commit()


def mark_completed(
    db: Session,
    run_id: str,
    *,
    status: str = "complete",
    segments_processed: Optional[int] = None,
    total_personas_generated: Optional[int] = None,
    segment_details: Optional[dict] = None,
    enrichment_stats: Optional[dict] = None,
    warnings: Optional[list] = None,
) -> None:
    """Mark a pipeline run as complete and store results."""
    updates = {
        PipelineRun.status: status,
        PipelineRun.current_step: "Done" if status == "complete" else f"Done ({status})",
        PipelineRun.progress_pct: 100.0,
        PipelineRun.completed_at: datetime.utcnow(),
        PipelineRun.segments_processed: segments_processed,
        PipelineRun.total_personas_generated: total_personas_generated,
        PipelineRun.segment_details: segment_details,
        PipelineRun.enrichment_stats: enrichment_stats,
        PipelineRun.warnings: warnings,
    }
    db.query(PipelineRun).filter(PipelineRun.id == run_id).update(updates, synchronize_session=False)
    db.commit()


def mark_failed(
    db: Session,
    run_id: str,
    *,
    error_message: str,
    error_step: Optional[str] = None,
) -> None:
    """Mark a pipeline run as failed and record the error."""
    db.query(PipelineRun).filter(PipelineRun.id == run_id).update({
        PipelineRun.status: "failed",
        PipelineRun.current_step: f"Failed at: {error_step}" if error_step else "Failed",
        PipelineRun.completed_at: datetime.utcnow(),
        PipelineRun.error_message: error_message,
        PipelineRun.error_step: error_step,
    }, synchronize_session=False)
    db.commit()


# ─── Read ─────────────────────────────────────────────────────────────────────

def get_pipeline_run(db: Session, run_id: str) -> Optional[PipelineRun]:
    """Get a single pipeline run by ID."""
    return db.query(PipelineRun).filter(PipelineRun.id == run_id).first()


def list_pipeline_runs(
    db: Session,
    data_source_id: int,
    *,
    limit: int = 20,
    offset: int = 0,
) -> List[PipelineRun]:
    """List pipeline runs for a data source, newest first."""
    return (
        db.query(PipelineRun)
        .filter(PipelineRun.data_source_id == data_source_id)
        .order_by(PipelineRun.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


# ─── Serialization ────────────────────────────────────────────────────────────

def pipeline_run_to_dict(run: PipelineRun) -> Dict[str, Any]:
    """Serialize a PipelineRun to a JSON-safe dict for API responses."""
    return {
        "pipeline_run_id": run.id,
        "data_source_id": run.data_source_id,
        "status": run.status,
        "current_step": run.current_step,
        "progress_pct": run.progress_pct,
        "filename": run.filename,
        "total_input_rows": run.total_input_rows,
        "detected_schema": run.detected_schema,
        "segments_processed": run.segments_processed,
        "total_personas_generated": run.total_personas_generated,
        "segment_details": run.segment_details,
        "enrichment_stats": run.enrichment_stats,
        "warnings": run.warnings,
        "error_message": run.error_message,
        "error_step": run.error_step,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "triggered_by": run.triggered_by,
    }
