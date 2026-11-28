from datetime import datetime

from ninja import Schema


class DocumentOut(Schema):
    id: int
    kind: str
    title: str
    original_name: str
    status: str
    error: str
    chunk_count: int
    pages_done: int
    pages_total: int
    content_hash: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnalysisOut(Schema):
    id: int
    status: str
    error: str
    target_id: int
    reference_id: int | None
    report: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
