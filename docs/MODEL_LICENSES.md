# Model Licenses & Offline Usage

> **Note:** No AI models are downloaded or bundled in Phase 1.

## Planned Dependencies & Licensing

| Component | Purpose | Typical License | Offline Notes |
| --- | --- | --- | --- |
| **PyTorch** | Deep learning runtime | BSD-3-Clause | Runs fully offline once installed |
| **Silero VAD** | Voice Activity Detection | MIT | Lightweight; weights cached locally in `models/` |
| **pyannote.audio** | Speaker diarization / overlap | MIT (models may have gated HF terms) | Requires one-time download (and HF token if using gated checkpoints), then runs offline |
| **FFmpeg** | Audio/video demuxing & cutting | LGPL / GPL (depends on build) | Local CLI binary; fully offline |
| **NumPy / SciPy / SoundFile** | Signal processing & audio I/O | BSD-3-Clause | Local Python packages; fully offline |

## Offline Operation Policy
- After initial setup and one-time model weight caching in `models/`, the application must not require internet access to process user media.
- Before bundling or redistributing any model weights in future phases, verify the exact license terms of the selected checkpoint.
