from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "Background Voice Cleaner"
    api_prefix: str = "/api/v1"
    phase: int = 2
    cors_origins: list[str] = ["http://localhost:5173"]
    storage_dir: Path = BASE_DIR / "storage"
    models_dir: Path = BASE_DIR / "models"

    # Upload & processing limits
    max_upload_size_bytes: int = 2 * 1024 * 1024 * 1024  # 2 GB
    upload_chunk_size_bytes: int = 1024 * 1024  # 1 MB
    ffmpeg_timeout_seconds: int = 600

    supported_audio_extensions: set[str] = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}
    supported_video_extensions: set[str] = {".mp4", ".mov", ".mkv", ".webm", ".avi"}

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "uploads"

    @property
    def extracted_audio_dir(self) -> Path:
        return self.storage_dir / "extracted_audio"

    @property
    def temp_dir(self) -> Path:
        return self.storage_dir / "temp"

    @property
    def exports_dir(self) -> Path:
        return self.storage_dir / "exports"

    @property
    def speaker_profiles_dir(self) -> Path:
        return self.storage_dir / "speaker_profiles"


settings = Settings()
