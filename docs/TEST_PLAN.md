# Test Plan

## Phase 1 Verification
- **Environment Check:** Verify Node.js, npm, Python, and FFmpeg are installed and accessible.
- **Backend Smoke Test:** Start FastAPI app and verify `GET /api/v1/health` returns `200 OK` with expected JSON payload.
- **Frontend Build/Dev Check:** Verify Vite + React + Tailwind CSS configuration builds/runs cleanly without errors.

## Planned Test Coverage (Phases 2–5)
- **Unit Tests (`backend/tests/`):**
  - Timestamp precision and interval merging/overlap logic.
  - Confidence threshold classification (`auto_cut` vs. `needs_review`).
  - Path traversal prevention and opaque ID validation.
- **Integration Tests:**
  - Upload -> audio extraction -> analysis -> export pipeline using short sample fixtures.
  - Verification that original files in `storage/uploads/` remain unmodified (checksums unchanged).
- **Frontend Tests:**
  - Interval review list interactions (approve/reject).
  - Waveform synchronization and rounded-second display formatting.
