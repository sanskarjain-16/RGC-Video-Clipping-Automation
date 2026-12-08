from datetime import datetime
from typing import Literal
from pydantic import BaseModel


class TimeRange(BaseModel):
    start: float
    end: float
    duration: float
    source_interval_ids: list[str] = []


class CutPlanResponse(BaseModel):
    file_id: str
    source_duration: float
    generated_at: datetime
    plan_version: int = 1
    approved_interval_ids: list[str]
    removal_ranges: list[TimeRange]
    retained_ranges: list[TimeRange]
    total_original_duration: float
    total_removal_duration: float
    total_retained_duration: float
    validation_status: Literal["valid", "empty", "full_removal_warning"]
    warnings: list[str] = []
    is_stale: bool = False
