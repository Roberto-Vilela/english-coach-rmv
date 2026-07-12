from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "English Coach - RMV"
    llm_api_url: str = "http://127.0.0.1:41733/v1"
    llm_model: str = "Ministral-3-3B-Instruct-2512-Q4_K_M.gguf"
    llm_api_key: str | None = None
    public_ws_base_url: str = "ws://127.0.0.1:8000"

    class Config:
        env_file = ".env"


settings = Settings()
