from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel


class ExportJobResponse(BaseModel):
    job_id: str
    file_id: str
    status: Literal["pending", "processing", "completed", "failed"]
    progress: int
    current_step: str
    output_filename: Optional[str] = None
    output_duration: Optional[float] = None
    error: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
