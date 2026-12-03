from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "My API"
    DATABASE_URL: str = "sqlite:///./test.db"
    
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 días para sesiones de trabajo prolongadas en fases de diseño
    GOOGLE_CLIENT_ID: str | None = None
    GEMINI_API_KEY: str | None = None
    GEMINI_API_KEYS: str | None = None
    GEMINI_MODEL: str = 'models/gemini-3.5-flash-lite'
    GEMINI_FALLBACK_MODELS: str = 'models/gemini-3.1-flash-lite,models/gemma-4-26b-a4b-it,models/gemini-3.5-flash'

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

settings = Settings()
