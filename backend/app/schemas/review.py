from typing import Literal, Optional
from pydantic import BaseModel

ReviewStatus = Literal["pending_review", "approved_for_removal", "rejected_keep"]


class ReviewDecisionUpdate(BaseModel):
    status: ReviewStatus
    acknowledge_overlap: bool = False


class BulkReviewUpdate(BaseModel):
    interval_ids: list[str]
    status: ReviewStatus
    acknowledge_overlap: bool = False


class ManualIntervalCreate(BaseModel):
    start: float
    end: float
    reason: str = "manual_selection"


class IntervalBoundsUpdate(BaseModel):
    start: float
    end: float


class IntervalSplitRequest(BaseModel):
    split_time: float


class IntervalMergeRequest(BaseModel):
    interval_ids: list[str]


class ReviewStateResponse(BaseModel):
    file_id: str
    decisions: dict[str, ReviewStatus]
    manual_intervals: list[dict] = []
    edited_intervals: dict[str, dict] = {}
    deleted_intervals: list[str] = []
    can_undo: bool
    can_redo: bool
