from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "English Coach - RMV"
    llm_provider: str = "nvidia"
    llm_api_url: str = "https://integrate.api.nvidia.com/v1"
    llm_model: str = "openai/gpt-oss-20b"
    llm_api_key: str | None = ""
    interview_response_timeout: float = 30.0
    interview_report_timeout: float = Field(default=90.0, gt=0, le=110)
    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    public_ws_base_url: str = "ws://127.0.0.1:17400"
    log_dir: str = str(Path(__file__).resolve().parents[2] / "logs")
    log_file: str = "app.log"
    local_only: bool = True
    admin_token: str | None = None
    session_db_path: str = str(Path(__file__).resolve().parents[2] / "data" / "sessions.sqlite3")

    class Config:
        env_file = ".env"


settings = Settings()
