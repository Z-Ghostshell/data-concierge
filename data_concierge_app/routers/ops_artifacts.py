"""Admin API for artifact volume summary and cleanup."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from data_concierge_app.artifacts.purge import build_summary, execute_purge_request
from data_concierge_app.database.connection import get_db
from data_concierge_app.deps.admin import require_admin_key
from data_concierge_app.schemas.ops_artifacts import ArtifactPurgeRequest, ArtifactSummaryResponse, PurgeReportResponse
from data_concierge_app.settings import get_settings

router = APIRouter(prefix="/api/v1/ops/artifacts", tags=["ops-artifacts"])


@router.get("/summary", response_model=ArtifactSummaryResponse)
def get_artifact_summary(
    _: None = Depends(require_admin_key),
) -> ArtifactSummaryResponse:
    return build_summary(get_settings())


@router.post("/preview", response_model=PurgeReportResponse)
def preview_artifact_purge(
    body: ArtifactPurgeRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> PurgeReportResponse:
    preview_body = body.model_copy(update={"confirm": False})
    return execute_purge_request(db, get_settings(), preview_body)


@router.post("/purge", response_model=PurgeReportResponse)
def purge_artifacts(
    body: ArtifactPurgeRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> PurgeReportResponse:
    purge_body = body.model_copy(update={"confirm": True})
    return execute_purge_request(db, get_settings(), purge_body)
