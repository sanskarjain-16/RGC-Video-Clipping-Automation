from fastapi import APIRouter

from app.schemas.review import (
    BulkReviewUpdate,
    IntervalBoundsUpdate,
    IntervalMergeRequest,
    IntervalSplitRequest,
    ManualIntervalCreate,
    ReviewDecisionUpdate,
    ReviewStateResponse,
)
from app.services.review_service import (
    bulk_update_decisions,
    create_manual_interval,
    delete_interval,
    get_review_state,
    merge_intervals,
    redo_decision,
    restore_decision,
    split_interval,
    undo_decision,
    update_decision,
    update_interval_bounds,
)

router = APIRouter(prefix="/files/{file_id}/reviews", tags=["reviews"])


@router.get("", response_model=ReviewStateResponse)
def get_reviews(file_id: str):
    return get_review_state(file_id)


@router.put("/{interval_id}", response_model=ReviewStateResponse)
def set_review(file_id: str, interval_id: str, body: ReviewDecisionUpdate):
    return update_decision(
        file_id, interval_id, body.status, body.acknowledge_overlap
    )


@router.post("/bulk", response_model=ReviewStateResponse)
def bulk_set_reviews(file_id: str, body: BulkReviewUpdate):
    return bulk_update_decisions(
        file_id, body.interval_ids, body.status, body.acknowledge_overlap
    )


@router.post("/undo", response_model=ReviewStateResponse)
def undo_review(file_id: str):
    return undo_decision(file_id)


@router.post("/redo", response_model=ReviewStateResponse)
def redo_review(file_id: str):
    return redo_decision(file_id)


@router.post("/{interval_id}/restore", response_model=ReviewStateResponse)
def restore_review(file_id: str, interval_id: str):
    return restore_decision(file_id, interval_id)


@router.post("/manual", response_model=ReviewStateResponse)
def add_manual_interval(file_id: str, body: ManualIntervalCreate):
    return create_manual_interval(file_id, body.start, body.end, body.reason)


@router.patch("/{interval_id}/bounds", response_model=ReviewStateResponse)
def patch_interval_bounds(file_id: str, interval_id: str, body: IntervalBoundsUpdate):
    return update_interval_bounds(file_id, interval_id, body.start, body.end)


@router.post("/{interval_id}/split", response_model=ReviewStateResponse)
def split_review_interval(file_id: str, interval_id: str, body: IntervalSplitRequest):
    return split_interval(file_id, interval_id, body.split_time)


@router.post("/merge", response_model=ReviewStateResponse)
def merge_review_intervals(file_id: str, body: IntervalMergeRequest):
    return merge_intervals(file_id, body.interval_ids)


@router.delete("/{interval_id}", response_model=ReviewStateResponse)
def remove_review_interval(file_id: str, interval_id: str):
    return delete_interval(file_id, interval_id)
