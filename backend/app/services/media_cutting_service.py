import logging
import os
import subprocess
from pathlib import Path
from fastapi import HTTPException, status

from app.core.config import settings
from app.services.cut_plan_service import get_cut_plan
from app.services.ffmpeg_service import FFmpegExecutionError, probe_media
from app.services.media_service import get_original_file_path, load_metadata
from app.utils.file_utils import safe_resolve_child

logger = logging.getLogger(__name__)


def validate_export_preconditions(file_id: str):
    meta = load_metadata(file_id)
    orig_path = get_original_file_path(file_id)
    plan = get_cut_plan(file_id)

    if plan.file_id != file_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cut plan does not belong to the requested file.",
        )
    if plan.is_stale:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cut plan is stale. Please regenerate the cut plan before exporting.",
        )
    if plan.validation_status == "empty" or not plan.removal_ranges:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No cuts are required for this recording.",
        )
    if plan.validation_status == "full_removal_warning" or not plan.retained_ranges:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cut plan removes the entire recording; no usable media remains.",
        )
    for r in plan.retained_ranges:
        if r.duration <= 0 or r.end <= r.start:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cut plan contains invalid retained range.",
            )
    return meta, orig_path, plan


def execute_media_cut(file_id: str, job_id: str) -> tuple[str, float]:
    meta, orig_path, plan = validate_export_preconditions(file_id)
    is_video = meta.media_type == "video"
    output_filename = "cleaned_video.mp4" if is_video else "cleaned_audio.wav"

    temp_dir = safe_resolve_child(settings.temp_dir, file_id)
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_out = safe_resolve_child(temp_dir, f"tmp_{job_id}_{output_filename}")

    export_dir = safe_resolve_child(settings.exports_dir, file_id)
    export_dir.mkdir(parents=True, exist_ok=True)
    final_out = safe_resolve_child(export_dir, output_filename)

    filter_parts: list[str] = []
    concat_inputs: list[str] = []
    n = len(plan.retained_ranges)

    for idx, r in enumerate(plan.retained_ranges):
        if is_video:
            filter_parts.append(
                f"[0:v]trim=start={r.start}:end={r.end},setpts=PTS-STARTPTS[v{idx}]"
            )
            filter_parts.append(
                f"[0:a]atrim=start={r.start}:end={r.end},asetpts=PTS-STARTPTS[a{idx}]"
            )
            concat_inputs.append(f"[v{idx}][a{idx}]")
        else:
            filter_parts.append(
                f"[0:a]atrim=start={r.start}:end={r.end},asetpts=PTS-STARTPTS[a{idx}]"
            )
            concat_inputs.append(f"[a{idx}]")

    if is_video:
        filter_parts.append(f"{''.join(concat_inputs)}concat=n={n}:v=1:a=1[outv][outa]")
        cmd = [
            "ffmpeg", "-y", "-i", str(orig_path),
            "-filter_complex", ";".join(filter_parts),
            "-map", "[outv]", "-map", "[outa]",
            "-c:v", "libx264", "-preset", "fast", "-c:a", "aac",
            str(temp_out),
        ]
    else:
        filter_parts.append(f"{''.join(concat_inputs)}concat=n={n}:v=0:a=1[outa]")
        cmd = [
            "ffmpeg", "-y", "-i", str(orig_path),
            "-filter_complex", ";".join(filter_parts),
            "-map", "[outa]",
            "-c:a", "pcm_s16le",
            str(temp_out),
        ]

    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=settings.ffmpeg_timeout_seconds,
            shell=False,
        )
        if res.returncode != 0:
            logger.error("FFmpeg export failed: %s", res.stderr.strip())
            raise FFmpegExecutionError("FFmpeg failed to cut media.")

        if not temp_out.exists() or temp_out.stat().st_size == 0:
            raise FFmpegExecutionError("Generated export file is empty or missing.")

        probe = probe_media(temp_out)
        out_dur = probe.get("duration") or 0.0
        if abs(out_dur - plan.total_retained_duration) > 0.75:
            raise FFmpegExecutionError(
                f"Output duration mismatch: expected ~{plan.total_retained_duration}s, got {out_dur}s."
            )

        os.replace(temp_out, final_out)
        return output_filename, out_dur
    except Exception:
        if temp_out.exists():
            temp_out.unlink(missing_ok=True)
        raise
