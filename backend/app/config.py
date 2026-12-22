from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://ctms:ctms_dev_password@localhost:5432/ctms"
    secret_key: str = "development-only-change-me"
    access_token_minutes: int = 60
    frontend_origins: str = "http://localhost:5173"
    upload_dir: str = "uploads"
    max_upload_mb: int = 10
    max_upload_files: int = 3
    db_pool_size: int = 10
    db_max_overflow: int = 5
    demo_mode: bool = True
    allow_registration: bool = True
    run_schema_init: bool = True
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self):
        return [x.strip() for x in self.frontend_origins.split(",") if x.strip()]

settings = Settings()
