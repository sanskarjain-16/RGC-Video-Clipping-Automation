# Background Voice Cleaner

**Background Voice Cleaner** is a local-first, browser-based application for detecting, reviewing, and removing unwanted background human speech from audio and video recordings while preserving the original uploaded file untouched.

## Features (Phases 1–5 Complete)

- **Upload & Media Preparation:** Chunked upload (up to 2 GB) for WAV, MP3, M4A, AAC, FLAC, OGG, MP4, MOV, MKV, WEBM, and AVI, with FFprobe validation and FFmpeg PCM WAV extraction.
- **Local AI Analysis:** Silero VAD + `pyannote/speaker-diarization-3.1` on CPU/GPU, dominant speaker estimation, background speech & overlap detection, and confidence classification.
- **Interactive Review Workspace:** Canvas waveform timeline with zoom/seek, neutral speaker legend, individual & bulk Approve/Keep/Restore controls, persistent Undo/Redo, and overlap acknowledgement.
- **Cut Plan & Non-Destructive Export:** Cut plan preview with stale-plan detection, FFmpeg `filter_complex` cutting/concatenation, FFprobe output validation, Original vs. Cleaned comparison player, and one-click download.

## Prerequisites

- **Node.js** 20+ and **npm**
- **Python** 3.13+
- **FFmpeg & FFprobe** installed and available on `PATH`
- **Hugging Face Token** (one-time setup for `pyannote/speaker-diarization-3.1` in `backend/.env` as `HF_TOKEN=...`)

## Quick Start

### Backend

```powershell
cd background-voice-cleaner\backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

### Frontend

```powershell
cd background-voice-cleaner\frontend
npm install
npm run dev
```

## Output Locations

- `storage/uploads/{file_id}/` — Original uploaded media, `metadata.json`, `analysis.json`, `review_decisions.json`, `cut_plan.json`
- `storage/extracted_audio/{file_id}/` — Extracted PCM WAV for video uploads
- `storage/exports/{file_id}/` — Validated `cleaned_audio.wav` or `cleaned_video.mp4` and `export_jobs.json`
- `models/pyannote/` — Cached local AI model weights

## Known Limitations

- Designed for single-user local execution (team authentication and cloud object storage are not yet implemented).
- Whispered or very distant speech may not always be detected by the underlying diarization model.
