#!/usr/bin/env python3
"""E2E: ТЗ DOCX + sample PDF → pipeline timing + gap analysis."""

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
for key, value in {
    "POSTGRES_HOST": "127.0.0.1",
    "POSTGRES_PORT": "5434",
    "REDIS_HOST": "127.0.0.1",
    "RABBITMQ_HOST": "127.0.0.1",
    "MINIO_ENDPOINT": "http://127.0.0.1:9000",
    "EMBEDDINGS_URL": "http://127.0.0.1:8081",
    "DOCLING_URL": "http://127.0.0.1:5001",
    "RERANK_URL": "http://127.0.0.1:8082",
}.items():
    os.environ.setdefault(key, value)

import django

django.setup()

from django.core.management import call_command

from apps.rag.models import Analysis, Document
from apps.rag.services.analyze import run_analysis
from apps.rag.services.pipeline import content_sha256, create_document, find_reusable_document, run_pipeline

TZ_DOCX = Path("/Users/evgenijsozykin/Downloads/ТЗ_мероприятия_по_надежности_ГПА_v6.docx")
PDF_SAMPLE = REPO / "sample_w3c_dummy.pdf"
PDF_HEAVY = REPO / "sample_fstec_117.pdf"
OUT = REPO / ".cursor" / "e2e_rag_gap_result.json"


def ensure_document(path: Path, kind: str, *, force: bool = False) -> Document:
    data = path.read_bytes()
    digest = content_sha256(data)
    existing = find_reusable_document(kind, digest)
    if existing and existing.status == Document.Status.READY and not force:
        print(f"reuse {path.name} id={existing.pk} chunks={existing.chunk_count}")
        return existing
    if existing:
        existing.delete()
    doc = create_document(kind, path.name, data)
    print(f"pipeline {path.name} id={doc.pk} bytes={len(data)}…")
    t0 = time.monotonic()
    run_pipeline(doc.pk)
    doc.refresh_from_db()
    print(
        f"pipeline_end status={doc.status} chunks={doc.chunk_count} "
        f"err={doc.error!r} sec={time.monotonic() - t0:.1f}"
    )
    if doc.status != Document.Status.READY:
        raise SystemExit(f"pipeline failed for {path.name}: {doc.error}")
    return doc


def analyze_target(target: Document) -> dict:
    analysis = Analysis.objects.create(target=target, reference=None, status=Analysis.Status.PENDING)
    t0 = time.monotonic()
    run_analysis(analysis.pk)
    analysis.refresh_from_db()
    report = analysis.report or {}
    print(
        f"analyze {target.original_name} status={analysis.status} "
        f"sec={time.monotonic() - t0:.1f} early={report.get('early_exit')} "
        f"summary={report.get('summary')}"
    )
    if analysis.status != Analysis.Status.DONE:
        raise SystemExit(f"analyze failed: {analysis.error}")
    return report


def main() -> None:
    if not TZ_DOCX.exists():
        raise SystemExit(f"Нет ТЗ: {TZ_DOCX}")
    if not PDF_SAMPLE.exists():
        raise SystemExit(f"Нет sample PDF: {PDF_SAMPLE}")
    call_command("migrate", interactive=False, verbosity=0)
    force = "--force" in sys.argv

    # Два файла: ТЗ (DOCX) + интернет-PDF; опционально тяжёлый PDF для тайминга
    results = {}
    for label, path in (("tz_docx", TZ_DOCX), ("sample_pdf", PDF_SAMPLE)):
        t0 = time.monotonic()
        doc = ensure_document(path, Document.Kind.TARGET, force=force)
        pipeline_sec = time.monotonic() - t0
        report = analyze_target(doc)
        results[label] = {
            "document_id": doc.pk,
            "name": doc.original_name,
            "chunks": doc.chunk_count,
            "pipeline_sec": round(pipeline_sec, 2),
            "report": report,
        }

    if "--heavy" in sys.argv and PDF_HEAVY.exists():
        t0 = time.monotonic()
        heavy = ensure_document(PDF_HEAVY, Document.Kind.TARGET, force=force)
        results["fstec_117_pdf"] = {
            "document_id": heavy.pk,
            "name": heavy.original_name,
            "chunks": heavy.chunk_count,
            "pipeline_sec": round(time.monotonic() - t0, 2),
            "report": analyze_target(heavy),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
