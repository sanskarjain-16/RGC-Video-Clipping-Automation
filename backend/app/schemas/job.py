from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel


class JobStatusResponse(BaseModel):
    job_id: str
    file_id: str
    job_type: Literal["audio_extraction", "analysis"]
    status: Literal["pending", "processing", "completed", "failed", "cancelled"]
    progress: int
    current_step: str
    error: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
