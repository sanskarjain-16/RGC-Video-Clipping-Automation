import json
import os
from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.cut_plan import CutPlanResponse, TimeRange
from app.services.detection_service import load_analysis
from app.services.review_service import get_effective_intervals, get_review_state
from app.utils.file_utils import safe_resolve_child, validate_project_id

CUT_PLAN_FILENAME = "cut_plan.json"


def _cut_plan_path(file_id: str) -> Path:
    validate_project_id(file_id)
    return safe_resolve_child(settings.uploads_dir, file_id, CUT_PLAN_FILENAME)


def _atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(data, encoding="utf-8")
    os.replace(tmp_path, path)


def mark_cut_plan_stale(file_id: str) -> None:
    path = _cut_plan_path(file_id)
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        if not data.get("is_stale", False):
            data["is_stale"] = True
            _atomic_write(path, json.dumps(data, indent=2))


def generate_cut_plan(file_id: str) -> CutPlanResponse:
    analysis = load_analysis(file_id)
    review = get_review_state(file_id)
    duration = analysis.duration

    approved_intervals = []
    warnings: list[str] = []
    has_overlap = False

    for iv in get_effective_intervals(file_id):
        if review.decisions.get(iv["id"]) != "approved_for_removal":
            continue
        if iv.get("classification") == "dominant":
            continue
        if iv["start"] < 0 or iv["end"] > duration or iv["end"] <= iv["start"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid interval timestamps for '{iv['id']}': [{iv['start']}, {iv['end']}].",
            )
        if iv.get("is_overlap"):
            has_overlap = True
        approved_intervals.append(iv)

    if has_overlap:
        warnings.append(
            "One or more approved intervals contain overlapping speech; main-speaker speech in those windows will also be removed."
        )

    # Sort chronologically and merge overlapping/adjacent intervals
    approved_intervals.sort(key=lambda x: (x["start"], x["end"]))
    merged_removals: list[TimeRange] = []

    for iv in approved_intervals:
        if merged_removals and iv["start"] <= merged_removals[-1].end + 1e-6:
            prev = merged_removals[-1]
            new_end = max(prev.end, iv["end"])
            src_ids = list(dict.fromkeys([*prev.source_interval_ids, iv["id"]]))
            merged_removals[-1] = TimeRange(
                start=prev.start,
                end=new_end,
                duration=round(new_end - prev.start, 6),
                source_interval_ids=src_ids,
            )
        else:
            merged_removals.append(
                TimeRange(
                    start=iv["start"],
                    end=iv["end"],
                    duration=round(iv["end"] - iv["start"], 6),
                    source_interval_ids=[iv["id"]],
                )
            )

    # Compute retained ranges
    retained: list[TimeRange] = []
    cursor = 0.0
    for rem in merged_removals:
        if rem.start > cursor + 1e-6:
            retained.append(
                TimeRange(
                    start=cursor,
                    end=rem.start,
                    duration=round(rem.start - cursor, 6),
                )
            )
        cursor = max(cursor, rem.end)
    if cursor < duration - 1e-6:
        retained.append(
            TimeRange(
                start=cursor,
                end=duration,
                duration=round(duration - cursor, 6),
            )
        )

    total_removal = round(sum(r.duration for r in merged_removals), 6)
    total_retained = round(sum(r.duration for r in retained), 6)

    if not merged_removals:
        val_status = "empty"
    elif total_retained <= 1e-6:
        val_status = "full_removal_warning"
        warnings.append("This cut plan removes the entire media duration.")
    else:
        val_status = "valid"

    path = _cut_plan_path(file_id)
    version = 1
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            version = int(old.get("plan_version", 0)) + 1
        except Exception:
            version = 1

    plan = CutPlanResponse(
        file_id=file_id,
        source_duration=duration,
        generated_at=datetime.now(timezone.utc),
        plan_version=version,
        approved_interval_ids=[iv["id"] for iv in approved_intervals],
        removal_ranges=merged_removals,
        retained_ranges=retained,
        total_original_duration=duration,
        total_removal_duration=total_removal,
        total_retained_duration=total_retained,
        validation_status=val_status,
        warnings=warnings,
        is_stale=False,
    )
    _atomic_write(path, plan.model_dump_json(indent=2))
    return plan


def get_cut_plan(file_id: str) -> CutPlanResponse:
    path = _cut_plan_path(file_id)
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cut plan not found. Generate a cut plan first.",
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    return CutPlanResponse(**data)


def delete_cut_plan(file_id: str) -> dict:
    path = _cut_plan_path(file_id)
    if path.exists():
        path.unlink()
    return {"file_id": file_id, "deleted": True}
