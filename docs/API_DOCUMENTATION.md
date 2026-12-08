# API Documentation

## Base URL
- Local development: `http://localhost:8000`
- API prefix: `/api/v1`

## Phase 1 Endpoints (Implemented)

### `GET /api/v1/health`
Health check endpoint to verify the backend service is running.

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "service": "background-voice-cleaner",
  "phase": 1
}
```

## Planned Endpoints (Phases 2–5, Not Yet Implemented)
- `POST /api/v1/media/upload` — Upload audio/video file and receive an opaque `media_id`.
- `POST /api/v1/jobs/analyze` — Start background voice analysis for a `media_id`.
- `GET /api/v1/jobs/{job_id}` — Poll analysis progress and retrieve detected intervals.
- `POST /api/v1/jobs/{job_id}/export` — Submit approved cut intervals and generate a cleaned export.
- `GET /api/v1/exports/{export_id}` — Download the cleaned media file.

> **Security Rule:** Endpoints must never accept or return raw server filesystem paths. All media and jobs are referenced by opaque UUIDs.
