from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Intelligent Cyber Compliance Tracker"
    app_env: str = "development"
    database_url: str = "sqlite:///./cyber_compliance.db"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen8:3b"
    ollama_timeout_seconds: float = 20.0
    embedding_model: str = "all-MiniLM-L6-v2"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    jwt_secret_key: str = ""
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
