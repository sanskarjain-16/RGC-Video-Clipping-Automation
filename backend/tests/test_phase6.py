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


def test_manual_interval_bounds_split_undo_and_cut_plan():
    client = TestClient(app)
    fid = "66666666-6666-6666-6666-666666666666"
    save_analysis(
        AnalysisResult(
            file_id=fid,
            duration=30.0,
            speaker_count=1,
            dominant_speaker=DominantSpeakerInfo(speaker_id="SPEAKER_00", is_uncertain=False, reason="Single"),
            speakers=[SpeakerSummary(speaker_id="SPEAKER_00", total_duration=20.0, turn_count=1, is_dominant=True)],
            intervals=[],
            background_count=0,
            overlap_count=0,
            processing_time_seconds=0.5,
            analyzed_at=datetime.now(timezone.utc),
        )
    )

    # Create manual interval (e.g., crew intro 0..5s)
    c1 = client.post(f"/api/v1/files/{fid}/reviews/manual", json={"start": 0.0, "end": 5.0, "reason": "crew_intro"})
    assert c1.status_code == 200
    manual_id = c1.json()["manual_intervals"][0]["id"]

    # Adjust bounds to 0.5..4.5
    b1 = client.patch(f"/api/v1/files/{fid}/reviews/{manual_id}/bounds", json={"start": 0.5, "end": 4.5})
    assert b1.status_code == 200
    assert b1.json()["manual_intervals"][0]["start"] == 0.5

    # Split at 2.5
    s1 = client.post(f"/api/v1/files/{fid}/reviews/{manual_id}/split", json={"split_time": 2.5})
    assert s1.status_code == 200
    assert len(s1.json()["manual_intervals"]) == 2

    # Undo split
    u1 = client.post(f"/api/v1/files/{fid}/reviews/undo")
    assert u1.status_code == 200
    assert len(u1.json()["manual_intervals"]) == 1

    # Approve and generate cut plan
    client.put(f"/api/v1/files/{fid}/reviews/{manual_id}", json={"status": "approved_for_removal"})
    plan = client.post(f"/api/v1/files/{fid}/cut-plan/generate")
    assert plan.status_code == 200
    assert plan.json()["total_removal_duration"] == 4.0
    assert plan.json()["total_retained_duration"] == 26.0
