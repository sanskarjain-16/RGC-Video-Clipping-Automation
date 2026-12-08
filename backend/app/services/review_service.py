import copy
import json
import os
from pathlib import Path
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.review import ReviewStateResponse, ReviewStatus
from app.services.detection_service import load_analysis
from app.utils.file_utils import generate_project_id, safe_resolve_child, validate_project_id

REVIEW_FILENAME = "review_decisions.json"


def _review_path(file_id: str) -> Path:
    validate_project_id(file_id)
    return safe_resolve_child(settings.uploads_dir, file_id, REVIEW_FILENAME)


def _atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def _load_raw_state(file_id: str) -> dict:
    analysis = load_analysis(file_id)
    path = _review_path(file_id)
    if path.exists():
        state = json.loads(path.read_text(encoding="utf-8"))
        state.setdefault("manual_intervals", [])
        state.setdefault("edited_intervals", {})
        state.setdefault("deleted_intervals", [])
    else:
        state = {
            "decisions": {iv.id: "pending_review" for iv in analysis.intervals},
            "manual_intervals": [],
            "edited_intervals": {},
            "deleted_intervals": [],
            "undo_stack": [],
            "redo_stack": [],
        }
        _atomic_write(path, state)
    return state


def _snapshot(state: dict) -> dict:
    return {
        "decisions": copy.deepcopy(state["decisions"]),
        "manual_intervals": copy.deepcopy(state.get("manual_intervals", [])),
        "edited_intervals": copy.deepcopy(state.get("edited_intervals", {})),
        "deleted_intervals": copy.deepcopy(state.get("deleted_intervals", [])),
    }


def _push_undo(state: dict) -> None:
    state["undo_stack"].append(_snapshot(state))
    state["redo_stack"] = []


def _mark_stale(file_id: str) -> None:
    from app.services.cut_plan_service import mark_cut_plan_stale
    mark_cut_plan_stale(file_id)


def _to_response(file_id: str, state: dict) -> ReviewStateResponse:
    return ReviewStateResponse(
        file_id=file_id,
        decisions=state["decisions"],
        manual_intervals=state.get("manual_intervals", []),
        edited_intervals=state.get("edited_intervals", {}),
        deleted_intervals=state.get("deleted_intervals", []),
        can_undo=len(state["undo_stack"]) > 0,
        can_redo=len(state["redo_stack"]) > 0,
    )


def get_effective_intervals(file_id: str) -> list[dict]:
    """Return merged list of analysis intervals (with edits) + manual intervals."""
    analysis = load_analysis(file_id)
    state = _load_raw_state(file_id)
    edited = state.get("edited_intervals", {})
    deleted = set(state.get("deleted_intervals", []))
    result = []
    for iv in analysis.intervals:
        if iv.id in deleted:
            continue
        d = iv.model_dump()
        if iv.id in edited:
            d["start"] = edited[iv.id]["start"]
            d["end"] = edited[iv.id]["end"]
        result.append(d)
    for m in state.get("manual_intervals", []):
        if m["id"] not in deleted:
            result.append(m)
    result.sort(key=lambda x: (x["start"], x["end"]))
    return result


def get_review_state(file_id: str) -> ReviewStateResponse:
    return _to_response(file_id, _load_raw_state(file_id))


def update_decision(
    file_id: str,
    interval_id: str,
    new_status: ReviewStatus,
    acknowledge_overlap: bool = False,
) -> ReviewStateResponse:
    intervals = get_effective_intervals(file_id)
    iv = next((i for i in intervals if i["id"] == interval_id), None)
    if iv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interval not found.")

    if new_status == "approved_for_removal":
        if iv.get("classification") == "dominant":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Main-speaker-only intervals cannot be approved for removal.",
            )
        if iv.get("confidence") == "low":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Low-confidence intervals cannot be approved for removal. Review or edit the interval manually first.",
            )
        if iv.get("is_overlap"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Overlapping speech cannot be approved for removal because the "
                    "primary speaker may be removed too. Create or trim a non-overlapping "
                    "manual interval first."
                ),
            )

    state = _load_raw_state(file_id)
    if state["decisions"].get(interval_id) == new_status:
        return _to_response(file_id, state)

    _push_undo(state)
    state["decisions"][interval_id] = new_status
    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)


def bulk_update_decisions(
    file_id: str,
    interval_ids: list[str],
    new_status: ReviewStatus,
    acknowledge_overlap: bool = False,
) -> ReviewStateResponse:
    iv_map = {i["id"]: i for i in get_effective_intervals(file_id)}
    for iid in interval_ids:
        iv = iv_map.get(iid)
        if iv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Interval '{iid}' not found.")
        if new_status == "approved_for_removal":
            if iv.get("classification") == "dominant":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot bulk-approve main-speaker-only intervals.")
            if iv.get("confidence") == "low":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot bulk-approve uncertain (low-confidence) intervals.")
            if iv.get("is_overlap"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Overlapping speech cannot be bulk-approved because the primary "
                        "speaker may be removed too. Create or trim non-overlapping "
                        "manual intervals first."
                    ),
                )

    state = _load_raw_state(file_id)
    _push_undo(state)
    for iid in interval_ids:
        state["decisions"][iid] = new_status
    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)


def create_manual_interval(file_id: str, start: float, end: float, reason: str = "manual_selection") -> ReviewStateResponse:
    analysis = load_analysis(file_id)
    if start < 0 or end > analysis.duration or end <= start:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid manual interval timestamps.")
    state = _load_raw_state(file_id)
    _push_undo(state)
    new_id = f"manual-{generate_project_id()[:8]}"
    state["manual_intervals"].append({
        "id": new_id,
        "start": round(start, 4),
        "end": round(end, 4),
        "speaker_id": "MANUAL",
        "classification": "background",
        "is_overlap": False,
        "confidence": "high",
        "status": "pending",
        "reason": reason,
    })
    state["decisions"][new_id] = "pending_review"
    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)


def update_interval_bounds(file_id: str, interval_id: str, start: float, end: float) -> ReviewStateResponse:
    analysis = load_analysis(file_id)
    if start < 0 or end > analysis.duration or end <= start:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid interval bounds.")
    state = _load_raw_state(file_id)
    _push_undo(state)

    manual = next((m for m in state["manual_intervals"] if m["id"] == interval_id), None)
    if manual is not None:
        manual["start"] = round(start, 4)
        manual["end"] = round(end, 4)
    elif any(i.id == interval_id for i in analysis.intervals):
        state["edited_intervals"][interval_id] = {"start": round(start, 4), "end": round(end, 4)}
    else:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interval not found.")

    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)


def split_interval(file_id: str, interval_id: str, split_time: float) -> ReviewStateResponse:
    intervals = get_effective_intervals(file_id)
    iv = next((i for i in intervals if i["id"] == interval_id), None)
    if iv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interval not found.")
    if split_time <= iv["start"] or split_time >= iv["end"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Split time must be strictly inside the interval.")

    state = _load_raw_state(file_id)
    _push_undo(state)
    orig_status = state["decisions"].get(interval_id, "pending_review")

    # Shorten original to [start, split_time] and add second half [split_time, end] as manual
    manual = next((m for m in state["manual_intervals"] if m["id"] == interval_id), None)
    if manual is not None:
        manual["end"] = round(split_time, 4)
    else:
        state["edited_intervals"][interval_id] = {"start": iv["start"], "end": round(split_time, 4)}

    new_id = f"split-{generate_project_id()[:8]}"
    state["manual_intervals"].append({
        **iv,
        "id": new_id,
        "start": round(split_time, 4),
        "end": iv["end"],
        "reason": "split_segment",
    })
    state["decisions"][new_id] = orig_status
    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)


def merge_intervals(file_id: str, interval_ids: list[str]) -> ReviewStateResponse:
    if len(interval_ids) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select at least 2 intervals to merge.")
    intervals = get_effective_intervals(file_id)
    selected = [i for i in intervals if i["id"] in interval_ids]
    if len(selected) != len(interval_ids):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more intervals not found.")

    state = _load_raw_state(file_id)
    _push_undo(state)
    new_start = min(i["start"] for i in selected)
    new_end = max(i["end"] for i in selected)
    new_id = f"merged-{generate_project_id()[:8]}"

    state["manual_intervals"] = [m for m in state["manual_intervals"] if m["id"] not in interval_ids]
    state["manual_intervals"].append({
        "id": new_id,
        "start": round(new_start, 4),
        "end": round(new_end, 4),
        "speaker_id": selected[0].get("speaker_id", "MANUAL"),
        "classification": "background",
        "is_overlap": any(i.get("is_overlap") for i in selected),
        "confidence": "high",
        "status": "pending",
        "reason": "merged_intervals",
    })
    state["decisions"][new_id] = "pending_review"
    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)


def undo_decision(file_id: str) -> ReviewStateResponse:
    state = _load_raw_state(file_id)
    if not state["undo_stack"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nothing to undo.")
    state["redo_stack"].append(_snapshot(state))
    prev = state["undo_stack"].pop()
    state["decisions"] = prev["decisions"]
    state["manual_intervals"] = prev.get("manual_intervals", [])
    state["edited_intervals"] = prev.get("edited_intervals", {})
    state["deleted_intervals"] = prev.get("deleted_intervals", [])
    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)


def redo_decision(file_id: str) -> ReviewStateResponse:
    state = _load_raw_state(file_id)
    if not state["redo_stack"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nothing to redo.")
    state["undo_stack"].append(_snapshot(state))
    nxt = state["redo_stack"].pop()
    state["decisions"] = nxt["decisions"]
    state["manual_intervals"] = nxt.get("manual_intervals", [])
    state["edited_intervals"] = nxt.get("edited_intervals", {})
    state["deleted_intervals"] = nxt.get("deleted_intervals", [])
    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)


def restore_decision(file_id: str, interval_id: str) -> ReviewStateResponse:
    return update_decision(file_id, interval_id, "pending_review")


def delete_interval(file_id: str, interval_id: str) -> ReviewStateResponse:
    intervals = get_effective_intervals(file_id)
    if not any(i["id"] == interval_id for i in intervals):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interval not found.")
    state = _load_raw_state(file_id)
    _push_undo(state)
    state["manual_intervals"] = [m for m in state.get("manual_intervals", []) if m["id"] != interval_id]
    if interval_id not in state["deleted_intervals"]:
        state["deleted_intervals"].append(interval_id)
    state["decisions"].pop(interval_id, None)
    _atomic_write(_review_path(file_id), state)
    _mark_stale(file_id)
    return _to_response(file_id, state)
