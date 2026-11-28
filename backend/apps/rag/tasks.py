import logging

from celery import shared_task

from apps.rag.services.analyze import run_analysis
from apps.rag.services.pipeline import run_pipeline

logger = logging.getLogger(__name__)


@shared_task
def pipeline_document(document_id: int) -> None:
    try:
        run_pipeline(document_id)
    except Exception as exc:
        logger.warning("pipeline document_id=%s failed: %s", document_id, exc)


@shared_task
def analyze_document(analysis_id: int) -> None:
    try:
        run_analysis(analysis_id)
    except Exception as exc:
        logger.warning("analyze analysis_id=%s failed: %s", analysis_id, exc)
