"""Retention cleanup for persisted run logs."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from data_concierge_app.database.models.run_log_line import RunLogLine


def purge_old_run_logs(db: Session, retention_days: int) -> int:
    if retention_days <= 0:
        return 0
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    deleted = db.query(RunLogLine).filter(RunLogLine.created_at < cutoff).delete()
    db.commit()
    return deleted
