import json
import logging
import subprocess
from pathlib import Path
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)


class MediaValidationError(Exception):
    """Raised when uploaded media is corrupt, empty, or lacks an audio stream."""


class FFmpegExecutionError(Exception):
    """Raised when FFmpeg or FFprobe fails or times out."""


def _parse_frame_rate(raw_rate: str | None) -> float | None:
    if not raw_rate or raw_rate == "0/0":
        return None
    if "/" in raw_rate:
        num_str, den_str = raw_rate.split("/", 1)
        try:
            num = float(num_str)
            den = float(den_str)
            return round(num / den, 3) if den != 0 else None
        except ValueError:
            return None
    try:
        return round(float(raw_rate), 3)
    except ValueError:
        return None


def probe_media(file_path: Path) -> dict[str, Any]:
    """Inspect media file using ffprobe without shell=True."""
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        logger.error("ffprobe timed out for %s", file_path.name)
        raise FFmpegExecutionError("Media inspection timed out.") from exc
    except FileNotFoundError as exc:
        logger.error("ffprobe binary not found")
        raise FFmpegExecutionError("FFprobe is not installed or not accessible.") from exc

    if result.returncode != 0:
        logger.warning("ffprobe failed for %s: %s", file_path.name, result.stderr.strip())
        raise MediaValidationError("File is corrupt or not a valid media container.")

    try:
        data = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise MediaValidationError("Unable to parse media metadata.") from exc

    streams = data.get("streams", [])
    fmt = data.get("format", {})

    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)

    if audio_stream is None:
        raise MediaValidationError("File does not contain a valid audio stream.")

    duration_raw = fmt.get("duration") or audio_stream.get("duration")
    try:
        duration = round(float(duration_raw), 3) if duration_raw is not None else None
    except ValueError:
        duration = None

    resolution = None
    frame_rate = None
    video_codec = None
    if video_stream is not None:
        video_codec = video_stream.get("codec_name")
        width = video_stream.get("width")
        height = video_stream.get("height")
        if width and height:
            resolution = f"{width}x{height}"
        frame_rate = _parse_frame_rate(
            video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")
        )

    return {
        "media_type": "video" if video_stream is not None else "audio",
        "format": (fmt.get("format_name") or "").split(",")[0] or file_path.suffix.lstrip("."),
        "duration": duration,
        "audio_codec": audio_stream.get("codec_name"),
        "video_codec": video_codec,
        "resolution": resolution,
        "frame_rate": frame_rate,
    }


def extract_audio_to_wav(input_path: Path, output_path: Path) -> None:
    """Extract audio stream from media file into PCM WAV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        str(output_path),
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=settings.ffmpeg_timeout_seconds,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        logger.error("ffmpeg extraction timed out for %s", input_path.name)
        raise FFmpegExecutionError("Audio extraction timed out.") from exc
    except FileNotFoundError as exc:
        logger.error("ffmpeg binary not found")
        raise FFmpegExecutionError("FFmpeg is not installed or not accessible.") from exc

    if result.returncode != 0:
        logger.error("ffmpeg failed for %s: %s", input_path.name, result.stderr.strip())
        raise FFmpegExecutionError("FFmpeg failed to extract audio from the media file.")

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise FFmpegExecutionError("Extracted audio file is missing or empty.")
