from pydantic_settings import BaseSettings, SettingsConfigDict
from secrets import token_urlsafe


class Settings(BaseSettings):
    app_name: str = "ClinNote"
    # Generated per process if the operator has not provided a persistent environment secret.
    # Tokens will expire across a restart in this case, but the signing key is not guessable.
    secret_key: str = token_urlsafe(48)
    database_url: str = "sqlite:///./data/clinnote.db"
    access_token_minutes: int = 60
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b"
    whisper_model: str = "base"
    # Recordings are deleted once transcribed unless this is turned on.
    keep_audio: bool = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
