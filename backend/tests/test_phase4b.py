from datetime import datetime, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.schemas.analysis import AnalysisResult, DetectionInterval, DominantSpeakerInfo, SpeakerSummary
from app.services.detection_service import save_analysis


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    yield


def _seed_analysis(file_id: str) -> AnalysisResult:
    result = AnalysisResult(
        file_id=file_id,
        duration=20.0,
        speaker_count=2,
        dominant_speaker=DominantSpeakerInfo(
            speaker_id="SPEAKER_00", is_uncertain=False, reason="Highest duration"
        ),
        speakers=[
            SpeakerSummary(speaker_id="SPEAKER_00", total_duration=12.0, turn_count=2, is_dominant=True),
            SpeakerSummary(speaker_id="SPEAKER_01", total_duration=5.0, turn_count=3, is_dominant=False),
        ],
        intervals=[
            DetectionInterval(
                id="iv-bg-high",
                start=2.0,
                end=4.0,
                speaker_id="SPEAKER_01",
                classification="background",
                is_overlap=False,
                confidence="high",
                status="pending",
                reason="non_dominant_speaker",
            ),
            DetectionInterval(
                id="iv-overlap",
                start=6.0,
                end=8.0,
                speaker_id="SPEAKER_01",
                classification="background",
                is_overlap=True,
                confidence="high",
                status="pending",
                reason="overlapping_speech",
            ),
            DetectionInterval(
                id="iv-low",
                start=10.0,
                end=11.0,
                speaker_id="SPEAKER_01",
                classification="background",
                is_overlap=False,
                confidence="low",
                status="pending",
                reason="uncertain_speaker",
            ),
            DetectionInterval(
                id="iv-dom",
                start=14.0,
                end=16.0,
                speaker_id="SPEAKER_00",
                classification="dominant",
                is_overlap=False,
                confidence="high",
                status="pending",
                reason="dominant_speaker",
            ),
        ],
        background_count=3,
        overlap_count=1,
        processing_time_seconds=1.2,
        analyzed_at=datetime.now(timezone.utc),
    )
    save_analysis(result)
    return result


def test_review_approve_reject_restore_undo_redo():
    client = TestClient(app)
    file_id = "11111111-1111-1111-1111-111111111111"
    _seed_analysis(file_id)

    # Initial state
    r0 = client.get(f"/api/v1/files/{file_id}/reviews")
    assert r0.status_code == 200
    assert r0.json()["decisions"]["iv-bg-high"] == "pending_review"
    assert r0.json()["can_undo"] is False

    # Approve high-confidence background interval
    r1 = client.put(f"/api/v1/files/{file_id}/reviews/iv-bg-high", json={"status": "approved_for_removal"})
    assert r1.status_code == 200
    assert r1.json()["decisions"]["iv-bg-high"] == "approved_for_removal"
    assert r1.json()["can_undo"] is True

    # Reject
    r2 = client.put(f"/api/v1/files/{file_id}/reviews/iv-bg-high", json={"status": "rejected_keep"})
    assert r2.status_code == 200
    assert r2.json()["decisions"]["iv-bg-high"] == "rejected_keep"

    # Sequential undo
    u1 = client.post(f"/api/v1/files/{file_id}/reviews/undo")
    assert u1.status_code == 200
    assert u1.json()["decisions"]["iv-bg-high"] == "approved_for_removal"
    assert u1.json()["can_redo"] is True

    u2 = client.post(f"/api/v1/files/{file_id}/reviews/undo")
    assert u2.status_code == 200
    assert u2.json()["decisions"]["iv-bg-high"] == "pending_review"

    # Redo
    rd = client.post(f"/api/v1/files/{file_id}/reviews/redo")
    assert rd.status_code == 200
    assert rd.json()["decisions"]["iv-bg-high"] == "approved_for_removal"

    # Restore
    rst = client.post(f"/api/v1/files/{file_id}/reviews/iv-bg-high/restore")
    assert rst.status_code == 200
    assert rst.json()["decisions"]["iv-bg-high"] == "pending_review"

    # Persistence check (fresh GET)
    persisted = client.get(f"/api/v1/files/{file_id}/reviews")
    assert persisted.status_code == 200
    assert persisted.json()["can_undo"] is True


def test_overlap_and_protection_rules():
    client = TestClient(app)
    file_id = "22222222-2222-2222-2222-222222222222"
    _seed_analysis(file_id)

    # Overlap without acknowledgement must fail
    ov_fail = client.put(f"/api/v1/files/{file_id}/reviews/iv-overlap", json={"status": "approved_for_removal"})
    assert ov_fail.status_code == 400

    # Acknowledgement must not bypass primary-speaker protection.
    ov_acknowledged = client.put(
        f"/api/v1/files/{file_id}/reviews/iv-overlap",
        json={"status": "approved_for_removal", "acknowledge_overlap": True},
    )
    assert ov_acknowledged.status_code == 400
    assert "primary speaker may be removed" in ov_acknowledged.json()["detail"]
    current = client.get(f"/api/v1/files/{file_id}/reviews")
    assert current.json()["decisions"]["iv-overlap"] == "pending_review"

    # Dominant speaker cannot be approved
    dom_fail = client.put(f"/api/v1/files/{file_id}/reviews/iv-dom", json={"status": "approved_for_removal"})
    assert dom_fail.status_code == 400

    # Bulk approve cannot include uncertain (low) or dominant
    bulk_low = client.post(
        f"/api/v1/files/{file_id}/reviews/bulk",
        json={"interval_ids": ["iv-bg-high", "iv-low"], "status": "approved_for_removal"},
    )
    assert bulk_low.status_code == 400

    # Bulk approve eligible succeeds
    bulk_ok = client.post(
        f"/api/v1/files/{file_id}/reviews/bulk",
        json={"interval_ids": ["iv-bg-high"], "status": "approved_for_removal"},
    )
    assert bulk_ok.status_code == 200
    assert bulk_ok.json()["decisions"]["iv-bg-high"] == "approved_for_removal"
