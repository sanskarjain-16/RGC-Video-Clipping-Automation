# AI Architecture (Planned for Phases 2–5)

> **Note:** No AI models or inference pipelines are implemented in Phase 1. This document defines the planned architecture.

## 1. Design Principles
- **Local-First Inference:** All models run locally on CPU or GPU after initial setup.
- **No Transcription:** The pipeline focuses strictly on voice activity, speaker diarization, and overlap detection.
- **Chunked Processing:** Long audio/video files are processed in bounded chunks to control memory usage.
- **Precision:** Internal timestamps are stored in high-precision floating-point seconds (e.g., millisecond resolution).

## 2. Planned Processing Pipeline

1. **Audio Extraction (FFmpeg):**
   - Extract mono 16 kHz PCM WAV audio from uploaded audio/video into `storage/temp/` without modifying `storage/uploads/`.
2. **Voice Activity Detection (Silero VAD):**
   - Segment audio into speech vs. non-speech regions.
   - Filter out non-speech background noise (music, fans, traffic, room tone).
3. **Speaker Diarization & Overlap Detection (pyannote.audio or equivalent):**
   - Cluster speech segments by speaker identity.
   - Identify the dominant/main speaker (e.g., by total speaking duration/energy).
   - Detect intervals containing non-dominant speakers or overlapping speech.
4. **Confidence Scoring & Cut Candidate Generation:**
   - Assign confidence scores to each detected background/overlapping interval.
   - High-confidence intervals -> `auto_cut` candidate.
   - Uncertain intervals -> `needs_review` for manual user decision.
   - Overlapping intervals -> mark the entire overlap window for removal.
5. **Media Cutting & Export (FFmpeg):**
   - Apply user-approved cut list to the original media stream(s) and write a new file to `storage/exports/`.
